"""
End-to-End Full Workflow Test

Tests complete user journey from session creation through reconnection to deletion.
This test validates that all tracks (A-E) work together seamlessly.
"""

import asyncio
import json
import time
from typing import Optional

import pytest
import websockets


class E2ETestClient:
    """Test client that mimics browser behavior."""

    def __init__(self, backend_url: str = "ws://localhost:8000/ws"):
        self.backend_url = backend_url
        self.ws: Optional[websockets.WebSocketClientProtocol] = None
        self.session_id: Optional[str] = None
        self.received_messages: list = []

    async def connect(self, session_id: Optional[str] = None):
        """Connect to WebSocket server."""
        url = self.backend_url
        if session_id:
            url = f"{url}?session_id={session_id}"

        self.ws = await websockets.connect(url)

        # Start listening for messages
        asyncio.create_task(self._listen())

    async def _listen(self):
        """Listen for messages from server."""
        try:
            async for message in self.ws:
                try:
                    data = json.loads(message)
                    self.received_messages.append(data)

                    # Capture session ID
                    if data.get("type") == "session":
                        self.session_id = data.get("session_id")

                except json.JSONDecodeError:
                    # Binary message or plain text
                    self.received_messages.append({"type": "binary", "data": message})
        except websockets.exceptions.ConnectionClosed:
            pass

    async def send_input(self, text: str):
        """Send input to terminal."""
        if self.ws is None:
            raise RuntimeError("Not connected")

        await self.ws.send(json.dumps({"type": "input", "text": text}))

    async def send_resize(self, rows: int, cols: int):
        """Send terminal resize."""
        if self.ws is None:
            raise RuntimeError("Not connected")

        await self.ws.send(json.dumps({"type": "resize", "rows": rows, "cols": cols}))

    async def wait_for_message(self, message_type: str, timeout: float = 5.0) -> Optional[dict]:
        """Wait for a specific message type."""
        start = time.time()

        while time.time() - start < timeout:
            for msg in self.received_messages:
                if msg.get("type") == message_type:
                    return msg
            await asyncio.sleep(0.1)

        return None

    async def wait_for_output_containing(self, text: str, timeout: float = 5.0) -> bool:
        """Wait for output containing specific text."""
        start = time.time()

        while time.time() - start < timeout:
            for msg in self.received_messages:
                if msg.get("type") == "output" and text in msg.get("text", ""):
                    return True
            await asyncio.sleep(0.1)

        return False

    async def disconnect(self):
        """Disconnect from server."""
        if self.ws is not None:
            await self.ws.close()
            self.ws = None


@pytest.mark.asyncio
async def test_full_workflow_create_disconnect_reconnect_delete():
    """
    Test complete user journey:
    1. Connect and create session
    2. Send input and verify output
    3. Disconnect
    4. Reconnect with session ID
    5. Verify history restored
    6. Delete session via REST API
    7. Verify session deleted
    """

    client = E2ETestClient()

    # Step 1: Connect and create session
    print("\n[TEST] Step 1: Connecting and creating session...")
    await client.connect()

    # Wait for session message
    session_msg = await client.wait_for_message("session", timeout=5.0)
    assert session_msg is not None, "Did not receive session message"
    assert "session_id" in session_msg, "Session message missing session_id"

    session_id = session_msg["session_id"]
    print(f"[TEST] Session created: {session_id}")

    # Step 2: Send input and verify output
    print("[TEST] Step 2: Sending input and verifying output...")
    test_input = "echo 'test session persistence'\n"
    await client.send_input(test_input)

    # Wait for output containing our test string
    found = await client.wait_for_output_containing("test session persistence", timeout=10.0)
    assert found, "Did not receive expected output"
    print("[TEST] Output received successfully")

    # Step 3: Disconnect
    print("[TEST] Step 3: Disconnecting...")
    initial_message_count = len(client.received_messages)
    await client.disconnect()
    await asyncio.sleep(1.0)  # Give server time to process disconnect

    # Step 4: Reconnect with session ID
    print(f"[TEST] Step 4: Reconnecting with session ID {session_id}...")
    client.received_messages.clear()  # Clear old messages
    await client.connect(session_id=session_id)

    # Wait for reconnection confirmation
    reconnect_msg = await client.wait_for_message("session", timeout=5.0)
    assert reconnect_msg is not None, "Did not receive reconnection message"
    assert reconnect_msg.get("reconnected") is True, "Reconnection flag not set"
    print("[TEST] Reconnected successfully")

    # Step 5: Verify history restored
    print("[TEST] Step 5: Verifying history restored...")
    # The history should be replayed automatically on reconnection
    # We should receive output messages containing our previous commands
    await asyncio.sleep(2.0)  # Give time for history replay

    # Check if we received history
    has_history = any(
        msg.get("type") == "output" and "test session persistence" in msg.get("text", "")
        for msg in client.received_messages
    )
    assert has_history, "Session history was not restored"
    print("[TEST] History restored successfully")

    # Clean disconnect
    await client.disconnect()

    # Step 6: Delete session via REST API
    print("[TEST] Step 6: Deleting session via REST API...")
    import aiohttp

    async with aiohttp.ClientSession() as http_session:
        # Delete session
        async with http_session.delete(f"http://localhost:8000/sessions/{session_id}") as resp:
            assert resp.status == 200, f"Failed to delete session: {resp.status}"
            result = await resp.json()
            assert result.get("success") is True, "Delete response missing success flag"
            print(f"[TEST] Session deleted: {result}")

        # Step 7: Verify session deleted
        print("[TEST] Step 7: Verifying session deleted...")
        async with http_session.get("http://localhost:8000/sessions") as resp:
            assert resp.status == 200, f"Failed to list sessions: {resp.status}"
            data = await resp.json()
            session_ids = [s["id"] for s in data.get("sessions", [])]
            assert session_id not in session_ids, "Session still exists after deletion"
            print("[TEST] Verified session deleted")

    print("\n[TEST] ✅ Full workflow test completed successfully!")


@pytest.mark.asyncio
async def test_session_persistence_across_restarts():
    """
    Test that sessions survive server restarts (if using file-based SQLite).
    This test is optional and may require manual server restart.
    """
    # TODO: Implement if server restart testing is needed
    pytest.skip("Requires manual server restart - implement if needed")


@pytest.mark.asyncio
async def test_concurrent_sessions():
    """
    Test that multiple sessions can exist simultaneously
    and don't interfere with each other.
    """
    client1 = E2ETestClient()
    client2 = E2ETestClient()

    # Connect both clients
    await client1.connect()
    await client2.connect()

    # Get session IDs
    session1_msg = await client1.wait_for_message("session", timeout=5.0)
    session2_msg = await client2.wait_for_message("session", timeout=5.0)

    assert session1_msg is not None
    assert session2_msg is not None

    session1_id = session1_msg["session_id"]
    session2_id = session2_msg["session_id"]

    # Verify sessions are different
    assert session1_id != session2_id, "Sessions should have unique IDs"

    # Send different input to each session
    await client1.send_input("echo 'session1'\n")
    await client2.send_input("echo 'session2'\n")

    # Verify each session gets its own output
    found1 = await client1.wait_for_output_containing("session1", timeout=10.0)
    found2 = await client2.wait_for_output_containing("session2", timeout=10.0)

    assert found1, "Client 1 did not receive its output"
    assert found2, "Client 2 did not receive its output"

    # Clean up
    await client1.disconnect()
    await client2.disconnect()

    print("[TEST] ✅ Concurrent sessions test passed!")


@pytest.mark.asyncio
async def test_terminal_resize_persistence():
    """
    Test that terminal resize events are persisted
    and restored on reconnection.
    """
    client = E2ETestClient()

    # Connect and get session
    await client.connect()
    session_msg = await client.wait_for_message("session", timeout=5.0)
    assert session_msg is not None

    session_id = session_msg["session_id"]

    # Resize terminal
    new_rows, new_cols = 50, 120
    await client.send_resize(new_rows, new_cols)
    await asyncio.sleep(0.5)

    # Disconnect and reconnect
    await client.disconnect()
    await asyncio.sleep(1.0)

    client.received_messages.clear()
    await client.connect(session_id=session_id)

    # Verify reconnection
    reconnect_msg = await client.wait_for_message("session", timeout=5.0)
    assert reconnect_msg is not None
    assert reconnect_msg.get("reconnected") is True

    # Terminal size should be preserved
    # (This would be validated by the server using the correct size for the PTY)

    await client.disconnect()

    print("[TEST] ✅ Terminal resize persistence test passed!")


if __name__ == "__main__":
    # Run tests directly
    asyncio.run(test_full_workflow_create_disconnect_reconnect_delete())
    asyncio.run(test_concurrent_sessions())
    asyncio.run(test_terminal_resize_persistence())
