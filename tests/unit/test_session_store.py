"""
Unit tests for SessionStore with enhanced schema and migration support.
"""

import asyncio
import gzip
import os
import sqlite3
import tempfile
import time
from pathlib import Path

import pytest

from core.session_store import Session, SessionStore


class TestSession:
    """Test Session dataclass with new fields."""

    def test_session_creation_with_defaults(self):
        """Test creating session with default values."""
        session = Session(id="test-123")
        assert session.id == "test-123"
        assert session.rows == 24
        assert session.cols == 80
        assert session.history == b""
        assert session.compressed is False

        # New fields
        assert session.pid is None
        assert session.alive is True
        assert session.window_title is None
        assert session.cursor_row == 0
        assert session.cursor_col == 0
        assert session.flow_control_paused is False
        assert session.flow_control_buffer_size == 0
        assert session.max_history_bytes == 52428800  # 50MB

    def test_session_creation_with_custom_values(self):
        """Test creating session with custom values."""
        session = Session(
            id="test-456",
            pid=12345,
            alive=True,
            window_title="Claude Code",
            cursor_row=10,
            cursor_col=25,
            flow_control_paused=True,
            flow_control_buffer_size=1024,
            max_history_bytes=1000000,
        )
        assert session.pid == 12345
        assert session.window_title == "Claude Code"
        assert session.cursor_row == 10
        assert session.cursor_col == 25
        assert session.flow_control_paused is True
        assert session.flow_control_buffer_size == 1024
        assert session.max_history_bytes == 1000000

    def test_append_output_basic(self):
        """Test appending output to session."""
        session = Session(id="test-789")
        session.append_output(b"Hello, ")
        session.append_output(b"world!")
        assert session.history == b"Hello, world!"

    def test_append_output_with_compression(self):
        """Test appending output decompresses automatically."""
        session = Session(id="test-comp")
        session.history = b"Initial data"
        session.compress_history()
        assert session.compressed is True

        # Append should decompress first
        session.append_output(b" + more data")
        assert session.compressed is False
        assert session.history == b"Initial data + more data"

    def test_append_output_enforces_size_limit(self):
        """Test history size limit enforcement (FIFO trim)."""
        session = Session(id="test-limit", max_history_bytes=100)

        # Add 150 bytes
        session.append_output(b"x" * 150)

        # Should be trimmed to 100 bytes
        assert len(session.history) == 100
        # Should have kept the most recent data (last 100 bytes)
        assert session.history == b"x" * 100

    def test_append_output_trim_with_multiple_appends(self):
        """Test size limit with multiple appends."""
        session = Session(id="test-multi", max_history_bytes=50)

        session.append_output(b"a" * 30)
        session.append_output(b"b" * 30)  # Total 60, should trim to 50

        assert len(session.history) == 50
        # Should have trimmed 10 bytes from the beginning
        # Started with: 30 'a's + 30 'b's = 60 bytes
        # After trim: last 50 bytes = 20 'a's + 30 'b's
        assert session.history == b"a" * 20 + b"b" * 30

    def test_is_expired(self):
        """Test session expiration check."""
        session = Session(id="test-expire")
        session.last_activity = time.time() - 7200  # 2 hours ago

        assert session.is_expired(timeout_seconds=3600) is True  # 1 hour timeout
        assert session.is_expired(timeout_seconds=10800) is False  # 3 hour timeout

    def test_touch(self):
        """Test updating last activity timestamp."""
        session = Session(id="test-touch")
        old_time = session.last_activity
        time.sleep(0.01)
        session.touch()
        assert session.last_activity > old_time

    def test_compression(self):
        """Test history compression."""
        session = Session(id="test-compress")
        session.history = b"x" * 1000
        session.compress_history()

        assert session.compressed is True
        assert len(session.history) < 1000
        assert session.decompress_history() == b"x" * 1000


class TestSessionStoreBasic:
    """Test basic SessionStore operations."""

    @pytest.mark.asyncio
    async def test_create_session(self):
        """Test creating a new session."""
        store = SessionStore()
        session = await store.create_session()

        assert session.id is not None
        assert session.alive is True
        assert session.pid is None

    @pytest.mark.asyncio
    async def test_create_session_with_id(self):
        """Test creating session with custom ID."""
        store = SessionStore()
        session = await store.create_session(session_id="custom-123")

        assert session.id == "custom-123"

    @pytest.mark.asyncio
    async def test_get_session(self):
        """Test retrieving a session."""
        store = SessionStore()
        created = await store.create_session(session_id="get-test")

        retrieved = await store.get_session("get-test")
        assert retrieved is not None
        assert retrieved.id == "get-test"

    @pytest.mark.asyncio
    async def test_get_nonexistent_session(self):
        """Test retrieving non-existent session returns None."""
        store = SessionStore()
        session = await store.get_session("nonexistent")
        assert session is None

    @pytest.mark.asyncio
    async def test_save_output(self):
        """Test saving output to session."""
        store = SessionStore()
        session = await store.create_session(session_id="output-test")

        await store.save_output("output-test", b"Hello")
        await store.save_output("output-test", b" World")

        history = await store.get_history("output-test")
        assert history == b"Hello World"

    @pytest.mark.asyncio
    async def test_save_output_marks_dirty(self):
        """Test that save_output marks session as dirty."""
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name

        try:
            store = SessionStore(db_path=db_path)
            session = await store.create_session(session_id="dirty-test")

            await store.save_output("dirty-test", b"data")
            assert "dirty-test" in store._dirty_sessions
        finally:
            store.close()
            os.unlink(db_path)

    @pytest.mark.asyncio
    async def test_auto_compression(self):
        """Test automatic compression when threshold exceeded."""
        store = SessionStore(auto_compress=True, compression_threshold=100)
        session = await store.create_session(session_id="compress-test")

        # Add data exceeding threshold
        await store.save_output("compress-test", b"x" * 150)

        retrieved = await store.get_session("compress-test")
        assert retrieved.compressed is True

    @pytest.mark.asyncio
    async def test_update_size(self):
        """Test updating terminal size."""
        store = SessionStore()
        session = await store.create_session(session_id="size-test")

        await store.update_size("size-test", rows=30, cols=100)

        retrieved = await store.get_session("size-test")
        assert retrieved.rows == 30
        assert retrieved.cols == 100

    @pytest.mark.asyncio
    async def test_delete_session(self):
        """Test deleting a session."""
        store = SessionStore()
        await store.create_session(session_id="delete-test")

        await store.delete_session("delete-test")

        retrieved = await store.get_session("delete-test")
        assert retrieved is None

    @pytest.mark.asyncio
    async def test_list_sessions(self):
        """Test listing all sessions."""
        store = SessionStore()
        await store.create_session(session_id="list-1")
        await store.create_session(session_id="list-2")
        await store.create_session(session_id="list-3")

        sessions = await store.list_sessions()
        assert len(sessions) == 3
        session_ids = {s.id for s in sessions}
        assert session_ids == {"list-1", "list-2", "list-3"}


class TestSessionStorePersistence:
    """Test SQLite persistence with new fields."""

    @pytest.mark.asyncio
    async def test_persist_session_with_new_fields(self):
        """Test persisting session with all new fields."""
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name

        try:
            store = SessionStore(db_path=db_path)
            session = await store.create_session(session_id="persist-test")

            # Update with new field values
            retrieved = await store.get_session("persist-test")
            retrieved.pid = 99999
            retrieved.alive = True
            retrieved.window_title = "Test Window"
            retrieved.cursor_row = 15
            retrieved.cursor_col = 40
            retrieved.flow_control_paused = True
            retrieved.flow_control_buffer_size = 2048

            await store._save_to_db(retrieved)

            # Close and reopen
            store.close()
            store2 = SessionStore(db_path=db_path)

            loaded = await store2.get_session("persist-test")
            assert loaded is not None
            assert loaded.pid == 99999
            assert loaded.alive is True
            assert loaded.window_title == "Test Window"
            assert loaded.cursor_row == 15
            assert loaded.cursor_col == 40
            assert loaded.flow_control_paused is True
            assert loaded.flow_control_buffer_size == 2048

            store2.close()
        finally:
            if os.path.exists(db_path):
                os.unlink(db_path)

    @pytest.mark.asyncio
    async def test_wal_mode_enabled(self):
        """Test that WAL mode is enabled."""
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name

        try:
            store = SessionStore(db_path=db_path)
            store._init_db()

            cursor = store._db.execute("PRAGMA journal_mode")
            mode = cursor.fetchone()[0]
            assert mode.upper() == "WAL"

            store.close()
        finally:
            if os.path.exists(db_path):
                os.unlink(db_path)
            # Clean up WAL files
            for ext in ["-wal", "-shm"]:
                wal_file = db_path + ext
                if os.path.exists(wal_file):
                    os.unlink(wal_file)


class TestSchemaMigration:
    """Test schema migration functionality."""

    @pytest.mark.asyncio
    async def test_migration_adds_new_columns(self):
        """Test that migration adds new columns to existing database."""
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name

        try:
            # Create old schema without new columns
            db = sqlite3.connect(db_path)
            db.execute(
                """
                CREATE TABLE sessions (
                    id TEXT PRIMARY KEY,
                    created_at REAL NOT NULL,
                    last_activity REAL NOT NULL,
                    rows INTEGER NOT NULL,
                    cols INTEGER NOT NULL,
                    history BLOB,
                    compressed INTEGER NOT NULL
                )
                """
            )
            db.commit()
            db.close()

            # Open with SessionStore (should trigger migration)
            store = SessionStore(db_path=db_path)
            store._init_db()

            # Check that new columns exist
            cursor = store._db.execute("PRAGMA table_info(sessions)")
            columns = {row[1] for row in cursor.fetchall()}

            assert "pid" in columns
            assert "alive" in columns
            assert "window_title" in columns
            assert "cursor_row" in columns
            assert "cursor_col" in columns
            assert "flow_control_paused" in columns
            assert "flow_control_buffer_size" in columns
            assert "max_history_bytes" in columns

            store.close()
        finally:
            if os.path.exists(db_path):
                os.unlink(db_path)

    @pytest.mark.asyncio
    async def test_migration_preserves_existing_data(self):
        """Test that migration preserves existing session data."""
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name

        try:
            # Create old schema and insert data
            db = sqlite3.connect(db_path)
            db.execute(
                """
                CREATE TABLE sessions (
                    id TEXT PRIMARY KEY,
                    created_at REAL NOT NULL,
                    last_activity REAL NOT NULL,
                    rows INTEGER NOT NULL,
                    cols INTEGER NOT NULL,
                    history BLOB,
                    compressed INTEGER NOT NULL
                )
                """
            )
            db.execute(
                """
                INSERT INTO sessions VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                ("old-session", time.time(), time.time(), 24, 80, b"old data", 0),
            )
            db.commit()
            db.close()

            # Open with SessionStore (should trigger migration)
            store = SessionStore(db_path=db_path)
            session = await store.get_session("old-session")

            assert session is not None
            assert session.id == "old-session"
            assert session.history == b"old data"
            assert session.rows == 24
            assert session.cols == 80

            # New fields should have default values
            assert session.pid is None
            assert session.alive is True
            assert session.cursor_row == 0
            assert session.cursor_col == 0

            store.close()
        finally:
            if os.path.exists(db_path):
                os.unlink(db_path)


class TestBatchedWrites:
    """Test batched write functionality."""

    @pytest.mark.asyncio
    async def test_flush_dirty_sessions(self):
        """Test flushing dirty sessions to database."""
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name

        try:
            store = SessionStore(db_path=db_path)
            session = await store.create_session(session_id="flush-test")

            # Save output (marks dirty)
            await store.save_output("flush-test", b"test data")
            assert "flush-test" in store._dirty_sessions

            # Flush
            await store._flush_dirty_sessions()
            assert len(store._dirty_sessions) == 0

            # Verify data was written
            store.close()
            store2 = SessionStore(db_path=db_path)
            loaded = await store2.get_session("flush-test")
            assert loaded.history == b"test data"

            store2.close()
        finally:
            if os.path.exists(db_path):
                os.unlink(db_path)

    @pytest.mark.asyncio
    async def test_flush_task_periodic(self):
        """Test periodic flush task."""
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name

        try:
            store = SessionStore(db_path=db_path)
            await store.start_flush_task(interval_seconds=0.1)

            session = await store.create_session(session_id="periodic-test")
            await store.save_output("periodic-test", b"periodic data")

            # Wait for flush
            await asyncio.sleep(0.2)

            # Should be flushed
            assert len(store._dirty_sessions) == 0

            await store.stop_flush_task()
            store.close()
        finally:
            if os.path.exists(db_path):
                os.unlink(db_path)

    @pytest.mark.asyncio
    async def test_flush_task_multiple_batches(self):
        """Test that flush task handles multiple batches correctly."""
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name

        try:
            store = SessionStore(db_path=db_path)
            await store.start_flush_task(interval_seconds=0.1)

            # Create session and add multiple outputs
            session = await store.create_session(session_id="batch-test")
            await store.save_output("batch-test", b"batch 1")
            await asyncio.sleep(0.15)  # Wait for first flush

            await store.save_output("batch-test", b" batch 2")
            await asyncio.sleep(0.15)  # Wait for second flush

            await store.save_output("batch-test", b" batch 3")

            # Stop and do final flush
            await store.stop_flush_task()

            # Verify all data was written
            store.close()
            store2 = SessionStore(db_path=db_path)
            loaded = await store2.get_session("batch-test")
            assert loaded is not None
            assert loaded.history == b"batch 1 batch 2 batch 3"

            store2.close()
        finally:
            if os.path.exists(db_path):
                os.unlink(db_path)


class TestCorruptionHandling:
    """Test database corruption handling."""

    @pytest.mark.asyncio
    async def test_corrupt_db_falls_back_to_memory(self):
        """Test that corrupted database falls back to in-memory."""
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name
            # Write invalid data
            f.write(b"NOT A VALID SQLITE DATABASE")

        try:
            # Should fall back to :memory:
            store = SessionStore(db_path=db_path)
            store._init_db()

            # Should still work
            session = await store.create_session(session_id="fallback-test")
            assert session is not None
            assert store.db_path == ":memory:"

            store.close()
        finally:
            if os.path.exists(db_path):
                os.unlink(db_path)


class TestCleanup:
    """Test session cleanup functionality."""

    @pytest.mark.asyncio
    async def test_cleanup_expired(self):
        """Test cleaning up expired sessions."""
        store = SessionStore()

        # Create session and make it expired
        session = await store.create_session(session_id="expired-test")
        session.last_activity = time.time() - 7200  # 2 hours ago

        # Cleanup with 1 hour max age
        removed = await store.cleanup_expired(max_age_hours=1)
        assert removed == 1

        # Session should be gone
        retrieved = await store.get_session("expired-test")
        assert retrieved is None

    @pytest.mark.asyncio
    async def test_cleanup_task(self):
        """Test background cleanup task."""
        store = SessionStore()
        await store.start_cleanup_task(interval_seconds=0.1, max_age_hours=0.001)

        # Create expired session
        session = await store.create_session(session_id="cleanup-task-test")
        session.last_activity = time.time() - 10  # 10 seconds ago

        # Wait for cleanup
        await asyncio.sleep(0.2)

        # Session should be cleaned up
        retrieved = await store.get_session("cleanup-task-test")
        assert retrieved is None

        await store.stop_cleanup_task()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
