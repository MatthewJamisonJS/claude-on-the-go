#!/usr/bin/env python3
"""
Simple manual test for WebSocket reconnection with scrollback history.

This is a minimal test that demonstrates:
1. Connecting and getting a session ID
2. Sending a command to generate output
3. Disconnecting
4. Reconnecting with the session ID
5. Receiving replayed history
"""

import asyncio
import json
import sys

import websockets


async def test_reconnection():
    """Test basic reconnection flow."""
    backend_url = "ws://localhost:8000/ws"

    print("=" * 60)
    print("Manual Reconnection Test")
    print("=" * 60)
    print()

    # Step 1: Initial connection
    print("Step 1: Initial connection...")
    ws = await websockets.connect(backend_url)
    print("✓ Connected")

    # Receive initial messages
    messages = []
    for _ in range(5):
        try:
            data = await asyncio.wait_for(ws.recv(), timeout=2.0)
            if isinstance(data, bytes):
                data = data.decode("utf-8")
            msg = json.loads(data)
            messages.append(msg)
            print(f"  Received: {msg.get('type')}")

            if msg.get("type") == "session":
                session_id = msg.get("session_id")
                print(f"  Session ID: {session_id}")
        except asyncio.TimeoutError:
            break

    if not session_id:
        print("✗ Failed to get session ID")
        return False

    # Step 2: Send a command
    print("\nStep 2: Sending test command...")
    cmd_msg = {"type": "input", "text": "echo 'Hello from reconnection test'\r"}
    await ws.send(json.dumps(cmd_msg).encode("utf-8"))
    print("✓ Command sent")

    # Wait for output
    await asyncio.sleep(1)

    # Receive output
    output_count = 0
    for _ in range(10):
        try:
            data = await asyncio.wait_for(ws.recv(), timeout=0.5)
            if isinstance(data, bytes):
                data = data.decode("utf-8")
            msg = json.loads(data)
            if msg.get("type") == "output":
                output_count += 1
        except asyncio.TimeoutError:
            break

    print(f"  Received {output_count} output messages")

    # Step 3: Disconnect
    print("\nStep 3: Disconnecting...")
    await ws.close()
    print("✓ Disconnected")

    # Wait a bit
    await asyncio.sleep(1)

    # Step 4: Reconnect with session_id
    print(f"\nStep 4: Reconnecting to session {session_id}...")
    reconnect_url = f"{backend_url}?session_id={session_id}"
    ws = await websockets.connect(reconnect_url)
    print("✓ Reconnected")

    # Wait for reconnection messages
    reconnected = False
    history_received = False

    for _ in range(10):
        try:
            data = await asyncio.wait_for(ws.recv(), timeout=2.0)
            if isinstance(data, bytes):
                data = data.decode("utf-8")
            msg = json.loads(data)

            msg_type = msg.get("type")
            print(f"  Received: {msg_type}")

            if msg_type == "session":
                if msg.get("reconnected") is True:
                    reconnected = True
                    print(f"    ✓ Reconnected flag: True")
                    print(f"    Session age: {msg.get('age_seconds', 0):.0f}s")

            elif msg_type == "output":
                if msg.get("is_replay") is True:
                    history_received = True
                    history_text = msg.get("text", "")
                    print(f"    ✓ History replay received: {len(history_text)} chars")
                    print(f"    Preview: {history_text[:100]}...")

        except asyncio.TimeoutError:
            break

    await ws.close()

    # Results
    print()
    print("=" * 60)
    print("Test Results:")
    print("=" * 60)
    print(f"Session ID obtained:     {'✓' if session_id else '✗'}")
    print(f"Reconnected flag set:    {'✓' if reconnected else '✗'}")
    print(f"History replay received: {'✓' if history_received else '✗'}")
    print()

    if session_id and reconnected and history_received:
        print("✓ TEST PASSED - All reconnection features working")
        return True
    else:
        print("✗ TEST FAILED - Some features not working")
        return False


if __name__ == "__main__":
    print("Make sure the backend is running on port 8000")
    print()

    try:
        success = asyncio.run(test_reconnection())
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\nTest interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\nTest failed with error: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)
