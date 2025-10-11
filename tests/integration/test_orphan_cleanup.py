"""
Integration tests for orphaned session cleanup.

Tests the detection and cleanup of sessions whose PTY processes have died.
"""

import asyncio
import os
import signal
import tempfile
import pytest
from core.pty_manager import PTYManager
from core.session_store import SessionStore
from core.cleanup import cleanup_orphaned_sessions, is_process_alive


@pytest.fixture
async def temp_db():
    """Create a temporary database for testing."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as f:
        db_path = f.name

    yield db_path

    # Cleanup
    try:
        os.unlink(db_path)
    except Exception:
        pass


@pytest.fixture
async def session_store(temp_db):
    """Create a SessionStore instance with temporary database."""
    store = SessionStore(db_path=temp_db)
    yield store
    store.close()


@pytest.mark.asyncio
async def test_is_process_alive():
    """Test the is_process_alive utility function."""
    # Test with current process (should be alive)
    current_pid = os.getpid()
    assert is_process_alive(current_pid) is True

    # Test with invalid PID (should be dead)
    assert is_process_alive(-1) is False
    assert is_process_alive(0) is False
    assert is_process_alive(None) is False

    # Test with non-existent PID (should be dead)
    assert is_process_alive(999999) is False


@pytest.mark.asyncio
async def test_orphan_detection_after_kill(session_store):
    """Test that orphaned sessions are detected after process is killed."""
    # Create session
    session = await session_store.create_session()

    # Spawn a long-running process
    pty = PTYManager(
        command="sleep",
        args=["30"],
        session_store=session_store,
        session_id=session.id,
    )

    await pty.spawn()
    await asyncio.sleep(0.2)

    # Verify session is alive
    updated_session = await session_store.get_session(session.id)
    assert updated_session.alive is True
    assert updated_session.pid is not None

    # Get PID and close PTY first (to prevent interference)
    pid = updated_session.pid
    await pty.close()

    # Now kill the process manually (simulating orphaned process)
    try:
        os.kill(pid, signal.SIGKILL)
    except ProcessLookupError:
        # Process already dead from PTY close - create a fake orphaned session
        pass

    # Wait for process to die
    await asyncio.sleep(0.3)

    # For this test, manually update the session to simulate an orphaned state
    # (where session thinks process is alive but it's actually dead)
    updated_session.pid = 999999  # Use impossible PID
    updated_session.alive = True
    if session_store.db_path != ":memory:":
        await session_store._save_to_db(updated_session)

    # Run cleanup
    orphaned_count = await cleanup_orphaned_sessions(session_store)
    assert orphaned_count == 1, f"Expected 1 orphaned session, found {orphaned_count}"

    # Verify session is now marked as dead
    updated_session = await session_store.get_session(session.id)
    assert updated_session.alive is False


@pytest.mark.asyncio
async def test_no_orphans_when_alive(session_store):
    """Test that running sessions are not marked as orphaned."""
    # Create session
    session = await session_store.create_session()

    # Spawn a long-running process
    pty = PTYManager(
        command="sleep",
        args=["30"],
        session_store=session_store,
        session_id=session.id,
    )

    await pty.spawn()
    await asyncio.sleep(0.2)

    # Verify session is alive
    updated_session = await session_store.get_session(session.id)
    assert updated_session.alive is True

    # Run cleanup (should find no orphans)
    orphaned_count = await cleanup_orphaned_sessions(session_store)
    assert orphaned_count == 0

    # Verify session is still alive
    updated_session = await session_store.get_session(session.id)
    assert updated_session.alive is True

    # Clean up
    await pty.close()


@pytest.mark.asyncio
async def test_multiple_sessions_cleanup(session_store):
    """Test cleanup with multiple sessions (some orphaned, some alive)."""
    # Create 3 sessions with fake orphaned PIDs
    sessions = []

    for i in range(3):
        session = await session_store.create_session()
        sessions.append(session)

        # First two sessions have fake dead PIDs, third has current process PID (alive)
        if i < 2:
            session.pid = 999990 + i  # Fake dead PIDs
            session.alive = True
        else:
            session.pid = os.getpid()  # Current process (alive)
            session.alive = True

        if session_store.db_path != ":memory:":
            await session_store._save_to_db(session)

    # Run cleanup
    orphaned_count = await cleanup_orphaned_sessions(session_store)
    assert orphaned_count == 2, f"Expected 2 orphaned sessions, found {orphaned_count}"

    # Verify first two are dead, third is alive
    for i in range(3):
        updated = await session_store.get_session(sessions[i].id)
        if i < 2:
            assert updated.alive is False, f"Session {i} should be dead"
        else:
            assert updated.alive is True, f"Session {i} should be alive"


@pytest.mark.asyncio
async def test_orphan_cleanup_with_no_pid(session_store):
    """Test that sessions without PID are not affected by cleanup."""
    # Create session without spawning PTY
    session = await session_store.create_session()

    # Verify session has no PID
    assert session.pid is None
    assert session.alive is True

    # Run cleanup
    orphaned_count = await cleanup_orphaned_sessions(session_store)
    assert orphaned_count == 0

    # Verify session is still alive
    updated = await session_store.get_session(session.id)
    assert updated.alive is True


@pytest.mark.asyncio
async def test_orphan_cleanup_persistence(session_store):
    """Test that orphan cleanup updates are persisted to database."""
    # Create session with fake dead PID
    session = await session_store.create_session()
    session.pid = 999995
    session.alive = True

    # Save to database
    if session_store.db_path != ":memory:":
        await session_store._save_to_db(session)

    # Run cleanup
    orphaned_count = await cleanup_orphaned_sessions(session_store)
    assert orphaned_count == 1

    # Close and reopen session store to verify persistence
    db_path = session_store.db_path
    session_id = session.id
    session_store.close()

    # Create new session store with same database
    new_store = SessionStore(db_path=db_path)

    # Load session from database
    loaded_session = await new_store.get_session(session_id)
    assert loaded_session is not None
    assert loaded_session.alive is False, f"Session should be dead but alive={loaded_session.alive}"
    assert loaded_session.pid == 999995

    # Cleanup
    new_store.close()
