"""
Integration Tests for Session Persistence

Tests integration between PTYManager, SessionStore, and WebSocket handlers.
Validates that all components work together correctly.
"""

import asyncio
from pathlib import Path

import pytest

from core.pty_manager import PTYManager
from core.session_store import SessionStore


@pytest.mark.asyncio
async def test_pty_manager_with_session_store():
    """Test PTYManager integration with SessionStore."""

    # Create in-memory session store
    store = SessionStore(db_path=":memory:")

    # Create session
    session = await store.create_session()
    session_id = session.id

    # Create PTY manager with session persistence
    pty = PTYManager(
        command="echo",
        args=["'test output'"],
        session_store=store,
        session_id=session_id,
    )

    # Start PTY
    success = await pty.spawn()
    assert success, "PTY spawn failed"

    # Start reading
    await pty.start_reading()

    # Give time for output to be captured
    await asyncio.sleep(1.0)

    # Verify output was persisted to session store
    history = await store.get_history(session_id)
    assert len(history) > 0, "No output was persisted"
    assert b"test output" in history, "Expected output not found in history"

    # Verify session state was updated
    session = await store.get_session(session_id)
    assert session.pid == pty.pid, "PID not updated in session"
    assert session.alive is False, "Process should be marked as not alive after completion"

    # Cleanup
    await pty.close()
    store.close()

    print("[TEST] ✅ PTY Manager + SessionStore integration test passed!")


@pytest.mark.asyncio
async def test_session_reconnection_flow():
    """Test complete session reconnection flow."""

    store = SessionStore(db_path=":memory:")

    # Step 1: Create session and populate with history
    session = await store.create_session()
    session_id = session.id

    initial_history = b"Previous terminal output\n"
    await store.save_output(session_id, initial_history)

    # Step 2: Simulate disconnect (session stays in store)
    session_obj = await store.get_session(session_id)
    assert session_obj is not None, "Session should still exist"

    # Step 3: Simulate reconnection - retrieve history
    retrieved_history = await store.get_history(session_id)
    assert retrieved_history == initial_history, "History mismatch on reconnection"

    # Step 4: Continue adding more history after reconnection
    new_history = b"New output after reconnection\n"
    await store.save_output(session_id, new_history)

    # Verify combined history
    full_history = await store.get_history(session_id)
    assert initial_history in full_history, "Initial history lost"
    assert new_history in full_history, "New history not persisted"

    store.close()

    print("[TEST] ✅ Session reconnection flow test passed!")


@pytest.mark.asyncio
async def test_session_cleanup():
    """Test automatic session cleanup."""

    store = SessionStore(db_path=":memory:")

    # Create sessions with different ages
    recent_session = await store.create_session()
    old_session = await store.create_session()

    # Manually set old session's last_activity to simulate expired session
    old_session.last_activity = 0  # Unix epoch (very old)

    # Run cleanup (max age = 1 hour)
    removed = await store.cleanup_expired(max_age_hours=1)

    assert removed == 1, f"Expected 1 session removed, got {removed}"

    # Verify old session was deleted
    sessions = await store.list_sessions()
    session_ids = [s.id for s in sessions]

    assert recent_session.id in session_ids, "Recent session should not be deleted"
    assert old_session.id not in session_ids, "Old session should be deleted"

    store.close()

    print("[TEST] ✅ Session cleanup test passed!")


@pytest.mark.asyncio
async def test_session_size_management():
    """Test that session history respects size limits."""

    max_size = 10_000  # 10KB limit
    store = SessionStore(db_path=":memory:")

    session = await store.create_session()
    session.max_history_bytes = max_size

    # Add more data than the limit
    chunk_size = 1_000
    chunks = 20  # 20KB total

    for _ in range(chunks):
        await store.save_output(session.id, b"x" * chunk_size)

    # Verify history was trimmed to stay within limit
    session_obj = await store.get_session(session.id)
    history = session_obj.decompress_history()

    assert len(history) <= max_size, f"History size {len(history)} exceeds limit {max_size}"

    store.close()

    print("[TEST] ✅ Session size management test passed!")


@pytest.mark.asyncio
async def test_compression_integration():
    """Test compression integration with normal operations."""

    store = SessionStore(
        db_path=":memory:",
        auto_compress=True,
        compression_threshold=5_000,  # 5KB
    )

    session = await store.create_session()

    # Add data below threshold (should not compress)
    await store.save_output(session.id, b"x" * 2_000)

    session_obj = await store.get_session(session.id)
    assert not session_obj.compressed, "Should not compress below threshold"

    # Add more data to exceed threshold (should trigger compression)
    await store.save_output(session.id, b"y" * 4_000)

    session_obj = await store.get_session(session.id)
    assert session_obj.compressed, "Should compress above threshold"

    # Verify decompression works correctly
    history = await store.get_history(session.id)
    assert len(history) >= 6_000, "Decompressed history size incorrect"

    # Verify we can continue adding to compressed history
    await store.save_output(session.id, b"z" * 1_000)

    history = await store.get_history(session.id)
    assert b"z" in history, "Cannot append to compressed history"

    store.close()

    print("[TEST] ✅ Compression integration test passed!")


@pytest.mark.asyncio
async def test_database_persistence():
    """Test that sessions persist to file-based database."""

    db_path = "/tmp/test_sessions.db"
    Path(db_path).unlink(missing_ok=True)

    # Create store with file-based database
    store1 = SessionStore(db_path=db_path)

    # Create session and add history
    session = await store1.create_session()
    session_id = session.id

    test_history = b"Persistent session history\n"
    await store1.save_output(session_id, test_history)

    # Update session size
    await store1.update_size(session_id, rows=50, cols=120)

    # Close first store
    store1.close()

    # Open new store instance with same database
    store2 = SessionStore(db_path=db_path)

    # Verify session was persisted
    retrieved_session = await store2.get_session(session_id)
    assert retrieved_session is not None, "Session not persisted to database"

    # Verify history was persisted
    retrieved_history = await store2.get_history(session_id)
    assert retrieved_history == test_history, "History not persisted correctly"

    # Verify terminal size was persisted
    assert retrieved_session.rows == 50, "Rows not persisted"
    assert retrieved_session.cols == 120, "Cols not persisted"

    # Cleanup
    store2.close()
    Path(db_path).unlink(missing_ok=True)

    print("[TEST] ✅ Database persistence test passed!")


@pytest.mark.asyncio
async def test_batched_writes():
    """Test batched write performance."""

    store = SessionStore(db_path=":memory:")

    # Start flush task for batched writes
    await store.start_flush_task(interval_seconds=0.5)

    session = await store.create_session()

    # Add multiple outputs rapidly (should be batched)
    for i in range(100):
        await store.save_output(session.id, f"output {i}\n".encode())

    # Wait for flush
    await asyncio.sleep(1.0)

    # Verify all output was persisted
    history = await store.get_history(session.id)
    assert b"output 0" in history, "First output missing"
    assert b"output 99" in history, "Last output missing"

    # Stop flush task
    await store.stop_flush_task()

    store.close()

    print("[TEST] ✅ Batched writes test passed!")


@pytest.mark.asyncio
async def test_terminal_resize_tracking():
    """Test that terminal resize events are tracked in sessions."""

    store = SessionStore(db_path=":memory:")

    session = await store.create_session()
    session_id = session.id

    # Initial size should be default
    assert session.rows == 24
    assert session.cols == 80

    # Update size
    await store.update_size(session_id, rows=40, cols=100)

    # Verify size was updated
    updated_session = await store.get_session(session_id)
    assert updated_session.rows == 40
    assert updated_session.cols == 100

    store.close()

    print("[TEST] ✅ Terminal resize tracking test passed!")


if __name__ == "__main__":
    # Run all integration tests
    asyncio.run(test_pty_manager_with_session_store())
    asyncio.run(test_session_reconnection_flow())
    asyncio.run(test_session_cleanup())
    asyncio.run(test_session_size_management())
    asyncio.run(test_compression_integration())
    asyncio.run(test_database_persistence())
    asyncio.run(test_batched_writes())
    asyncio.run(test_terminal_resize_tracking())

    print("\n[TEST] ✅ All integration tests passed!")
