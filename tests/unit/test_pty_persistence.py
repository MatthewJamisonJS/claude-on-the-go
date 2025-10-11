"""
Unit tests for PTY Manager output persistence integration.

Tests the integration between PTYManager and SessionStore for:
- Output persistence with batching
- PID tracking on start/stop
- Alive status updates
- Session state updates on resize
"""

import asyncio
import os
import tempfile
import pytest
from core.pty_manager import PTYManager
from core.session_store import SessionStore, Session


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
async def test_pty_output_persistence(session_store):
    """Test that PTY output is persisted to SessionStore."""
    # Create session
    session = await session_store.create_session()

    # Create PTY manager with session store
    pty = PTYManager(
        command="echo",
        args=["Hello, World!"],
        session_store=session_store,
        session_id=session.id,
    )

    # Start reading
    await pty.start_reading()

    # Wait for output
    await asyncio.sleep(0.5)

    # Read output from queue
    output = await pty.read_output(timeout=1.0)

    # Close PTY
    await pty.close()

    # Wait for final flush (batched writes)
    await asyncio.sleep(0.2)

    # Check session history
    history = await session_store.get_history(session.id)
    assert len(history) > 0
    assert b"Hello, World!" in history


@pytest.mark.asyncio
async def test_pty_pid_tracking(session_store):
    """Test that PID is tracked on PTY start."""
    # Create session
    session = await session_store.create_session()

    # Create PTY manager
    pty = PTYManager(
        command="sleep",
        args=["10"],
        session_store=session_store,
        session_id=session.id,
    )

    # Spawn process
    success = await pty.spawn()
    assert success

    # Wait for session update
    await asyncio.sleep(0.1)

    # Check session has PID
    updated_session = await session_store.get_session(session.id)
    assert updated_session.pid is not None
    assert updated_session.pid == pty.process.pid
    assert updated_session.alive is True

    # Close PTY
    await pty.close()


@pytest.mark.asyncio
async def test_pty_alive_status_on_eof(session_store):
    """Test that alive status is set to False on EOF."""
    # Create session
    session = await session_store.create_session()

    # Create PTY manager with short-lived command
    pty = PTYManager(
        command="echo",
        args=["test"],
        session_store=session_store,
        session_id=session.id,
    )

    # Start reading
    await pty.start_reading()

    # Wait for process to complete
    await asyncio.sleep(1.0)

    # Check session is marked as not alive
    updated_session = await session_store.get_session(session.id)
    assert updated_session.alive is False


@pytest.mark.asyncio
async def test_pty_resize_updates_session(session_store):
    """Test that terminal resize updates session rows/cols."""
    # Create session
    session = await session_store.create_session()

    # Create PTY manager
    pty = PTYManager(
        command="cat",
        session_store=session_store,
        session_id=session.id,
    )

    # Spawn process
    await pty.spawn()

    # Resize terminal
    await pty.resize(50, 120)

    # Wait for update
    await asyncio.sleep(0.1)

    # Check session has updated dimensions
    updated_session = await session_store.get_session(session.id)
    assert updated_session.rows == 50
    assert updated_session.cols == 120

    # Close PTY
    await pty.close()


@pytest.mark.asyncio
async def test_pty_persistence_with_flush_task(session_store):
    """Test that flush task flushes dirty sessions to database."""
    # Start flush task for batched writes
    await session_store.start_flush_task(interval_seconds=0.2)

    # Create session and mark it dirty
    session = await session_store.create_session()
    await session_store.save_output(session.id, b"Test output")

    # Wait for flush cycle
    await asyncio.sleep(0.5)

    # Stop flush task
    await session_store.stop_flush_task()

    # Reload from database to verify persistence
    session_store._sessions.clear()  # Clear in-memory cache
    reloaded = await session_store.get_session(session.id)

    # Check that output was persisted
    assert reloaded is not None
    history = reloaded.decompress_history()
    assert b"Test output" in history


@pytest.mark.asyncio
async def test_pty_without_session_store():
    """Test that PTY works without session_store (backward compatibility)."""
    # Create PTY manager without session store
    pty = PTYManager(command="echo", args=["test"])

    # Start reading
    await pty.start_reading()

    # Wait for output
    await asyncio.sleep(0.5)

    # Read output
    output = await pty.read_output(timeout=1.0)
    assert b"test" in output

    # Close PTY
    await pty.close()
