# Session Persistence - Technical Design Document

## Overview

This document outlines the design for **persistent session storage** in claude-on-the-go, enabling users to disconnect and reconnect to their Claude Code CLI sessions without losing state. This addresses the user requirement: "The ability for this to work without a scoped time-limit on your session" and "Being able to come back to your terminal session flawlessly."

**Status**: Planning Phase (Week 3-4 implementation)
**Author**: Claude Code Assistant
**Date**: 2025-10-10

---

## 1. Current Architecture Analysis

### 1.1 Existing Session Management

**Location**: `legacy/backend/session_manager.py` (183 LOC)

The system currently has **partial session persistence**:

```python
@dataclass
class Session:
    id: str                      # UUID session identifier
    pid: int                     # Claude process PID
    created_at: float           # Unix timestamp
    last_activity: float        # Last interaction timestamp
    rows: int                   # Terminal rows (24 default)
    cols: int                   # Terminal columns (80 default)
    claude_wrapper: any         # Reference to live ClaudeWrapper instance
```

**Current capabilities:**
- Sessions survive WebSocket disconnections
- Sessions can be reconnected via `session_id` query parameter
- Sessions expire after 1 hour of inactivity (configurable)
- In-memory storage only (data lost on server restart)

**Current limitations:**
- **No scrollback buffer persistence** - Terminal history lost on disconnect
- **In-memory only** - All sessions lost on server crash/restart
- **No PTY state serialization** - Cannot resume exact cursor position
- **No SQLite persistence** - Despite `core/session_store.py` existing

### 1.2 PTY State Management

**Location**: `core/pty_manager.py` (380 LOC)

The PTY manager uses `pexpect.spawn` to control the Claude process:

```python
class PTYManager:
    def __init__(self):
        self.process: Optional[pexpect.spawn] = None
        self.flow_control = FlowControl(high_watermark=100_000, low_watermark=10_000)
        self._output_queue: asyncio.Queue = asyncio.Queue()
```

**PTY state to preserve:**
- **Process state**: PID, alive status, window size (rows/cols)
- **Output buffer**: Currently in `asyncio.Queue` (ephemeral)
- **Flow control state**: Buffer size, paused status
- **Terminal history**: No current mechanism to capture scrollback

**Key observation**: The `pexpect` library does **not** support serializing PTY state. We cannot "freeze" a running process and resume it later. Instead, we must:
1. Capture all terminal output to a persistent buffer
2. Replay the buffer on reconnection
3. Continue streaming from where we left off

### 1.3 Session Store (Core Module)

**Location**: `core/session_store.py` (419 LOC)

This module **already exists** and implements:
- SQLite-based session persistence
- Gzip compression for large histories (threshold: 10KB)
- Session CRUD operations
- Automatic cleanup of expired sessions

**Current schema:**
```sql
CREATE TABLE sessions (
    id TEXT PRIMARY KEY,
    created_at REAL NOT NULL,
    last_activity REAL NOT NULL,
    rows INTEGER NOT NULL,
    cols INTEGER NOT NULL,
    history BLOB,           -- Compressed terminal output
    compressed INTEGER NOT NULL
)
```

**However**, this module is **not currently integrated** with the legacy backend. The legacy backend uses `SessionManager` (in-memory), while `core/session_store.py` exists unused.

---

## 2. Design Requirements

### 2.1 Functional Requirements

1. **FR1: Scrollback Buffer Persistence**
   - Capture all terminal output to SQLite
   - Compress buffers > 10KB using gzip
   - Replay full history on reconnection

2. **FR2: Session Reconnection Flow**
   - Client provides `session_id` in WebSocket query params
   - Server replays scrollback buffer to client
   - Server resumes live streaming from current position

3. **FR3: Session Timeout Policies**
   - Active sessions: No timeout (user requirement: "no time-limit")
   - Idle sessions: Configurable timeout (default: 24 hours, not 1 hour)
   - Orphaned sessions (Claude process died): Cleanup after 1 hour

4. **FR4: Server Restart Resilience**
   - Sessions survive server restarts
   - SQLite database persists to disk
   - Sessions auto-recover if Claude process still running

5. **FR5: Session List API**
   - REST endpoint to list all sessions
   - Show session metadata (age, last activity, alive status)
   - Enable session cleanup via API

### 2.2 Non-Functional Requirements

1. **NFR1: Performance**
   - Scrollback replay: < 2 seconds for 10MB buffer
   - SQLite writes: Async, non-blocking
   - Compression: Automatic for buffers > 10KB

2. **NFR2: Storage Efficiency**
   - Gzip compression for large histories (10:1 ratio typical)
   - Automatic pruning of old sessions
   - Configurable max history size per session (default: 50MB uncompressed)

3. **NFR3: Reliability**
   - SQLite WAL mode for crash recovery
   - Atomic session updates
   - Graceful handling of corrupted sessions

4. **NFR4: Mobile UX**
   - Reconnection indicator (e.g., "Reconnecting to session...")
   - Scrollback replay with progress indicator
   - Seamless transition to live streaming

---

## 3. Technical Design

### 3.1 Enhanced SQLite Schema

**Location**: `core/session_store.py` (extend existing schema)

```sql
CREATE TABLE sessions (
    -- Existing fields
    id TEXT PRIMARY KEY,
    created_at REAL NOT NULL,
    last_activity REAL NOT NULL,
    rows INTEGER NOT NULL,
    cols INTEGER NOT NULL,
    history BLOB,                    -- Compressed scrollback buffer
    compressed INTEGER NOT NULL,

    -- New fields for enhanced persistence
    pid INTEGER,                     -- Claude process PID (nullable if dead)
    alive INTEGER DEFAULT 1,         -- 1 if Claude process alive, 0 if dead
    window_title TEXT,               -- Optional window title from Claude
    cursor_row INTEGER DEFAULT 0,    -- Last known cursor row
    cursor_col INTEGER DEFAULT 0,    -- Last known cursor column
    flow_control_paused INTEGER DEFAULT 0,
    flow_control_buffer_size INTEGER DEFAULT 0,
    max_history_bytes INTEGER DEFAULT 52428800  -- 50MB default
);

-- Index for session cleanup queries
CREATE INDEX idx_last_activity ON sessions(last_activity);
CREATE INDEX idx_alive ON sessions(alive);
```

**Migration strategy**: Add new columns with `ALTER TABLE` (backward compatible).

### 3.2 Session State Serialization

**Enhanced `Session` dataclass** (in `core/session_store.py`):

```python
from dataclasses import dataclass, field
from typing import Optional
import time
import gzip

@dataclass
class Session:
    """Represents a persistent Claude session with full state."""

    # Identity
    id: str
    created_at: float = field(default_factory=time.time)
    last_activity: float = field(default_factory=time.time)

    # Terminal dimensions
    rows: int = 24
    cols: int = 80

    # Scrollback buffer
    history: bytes = b""
    compressed: bool = False
    max_history_bytes: int = 52428800  # 50MB default

    # PTY state
    pid: Optional[int] = None
    alive: bool = True
    window_title: Optional[str] = None

    # Cursor position (best-effort tracking)
    cursor_row: int = 0
    cursor_col: int = 0

    # Flow control state
    flow_control_paused: bool = False
    flow_control_buffer_size: int = 0

    def append_output(self, data: bytes) -> None:
        """Append terminal output to history with size limit."""
        if self.compressed:
            # Decompress, append, re-compress
            current = gzip.decompress(self.history)
            current += data

            # Enforce max size (trim from start if needed)
            if len(current) > self.max_history_bytes:
                trim_size = len(current) - self.max_history_bytes
                current = current[trim_size:]

            self.history = gzip.compress(current)
        else:
            self.history += data

            # Enforce max size
            if len(self.history) > self.max_history_bytes:
                trim_size = len(self.history) - self.max_history_bytes
                self.history = self.history[trim_size:]

            # Auto-compress if threshold exceeded
            if len(self.history) > 10_000:
                self.history = gzip.compress(self.history)
                self.compressed = True

        self.touch()

    def get_history(self) -> bytes:
        """Get decompressed scrollback buffer."""
        if self.compressed:
            return gzip.decompress(self.history)
        return self.history

    def touch(self) -> None:
        """Update last activity timestamp."""
        self.last_activity = time.time()

    def is_expired(self, timeout_seconds: int = 86400) -> bool:
        """Check if session expired (default: 24 hours)."""
        return time.time() - self.last_activity > timeout_seconds

    def age_seconds(self) -> float:
        """Get session age in seconds."""
        return time.time() - self.created_at
```

### 3.3 PTY Manager Integration

**Location**: `core/pty_manager.py` (modifications)

Integrate `SessionStore` into `PTYManager` to persist output:

```python
class PTYManager:
    def __init__(
        self,
        command: str = "claude",
        session_store: Optional[SessionStore] = None,
        session_id: Optional[str] = None,
        **kwargs
    ):
        self.command = command
        self.session_store = session_store
        self.session_id = session_id
        self.process: Optional[pexpect.spawn] = None
        # ... existing fields

    async def _read_loop(self) -> None:
        """Read loop with session persistence."""
        read_size = 4096

        while self._running and self.process is not None:
            try:
                if self.flow_control.paused:
                    await asyncio.sleep(0.01)
                    continue

                # Read from PTY
                output = self.process.read_nonblocking(size=read_size, timeout=0)

                if output:
                    # Persist to session store
                    if self.session_store and self.session_id:
                        await self.session_store.save_output(
                            self.session_id,
                            output.encode('utf-8') if isinstance(output, str) else output
                        )

                    # Update flow control
                    should_pause = self.flow_control.add_bytes(len(output))

                    # Queue for WebSocket streaming
                    await self._output_queue.put(output)

            except pexpect.TIMEOUT:
                await asyncio.sleep(0.01)
            except pexpect.EOF:
                # Mark session as dead
                if self.session_store and self.session_id:
                    session = await self.session_store.get_session(self.session_id)
                    if session:
                        session.alive = False
                        await self.session_store._save_to_db(session)
                break
```

### 3.4 WebSocket Reconnection Flow

**Location**: `legacy/backend/app.py` (modifications to `ConnectionManager.connect`)

```python
async def connect(
    self,
    websocket: WebSocket,
    auth_token: Optional[str] = None,
    session_id: Optional[str] = None,
):
    """Handle WebSocket connection with session reconnection."""

    # Authentication check
    if not self.auth_manager.verify(auth_token):
        await websocket.close(code=1008, reason="Authentication required")
        return

    # Accept connection
    await websocket.accept()
    self.active_connections.add(websocket)

    # Initialize session store (if not already done)
    if not hasattr(self, 'session_store'):
        db_path = os.getenv('SQLITE_PATH', './sessions.db')
        self.session_store = SessionStore(db_path=db_path, auto_compress=True)

    # Check for session reconnection
    if session_id:
        session = await self.session_store.get_session(session_id)

        if session and session.alive:
            self._log(f"[WS] Reconnecting to session {session_id}")

            # Send reconnection message
            await self._send_json(websocket, {
                "type": "session",
                "session_id": session_id,
                "reconnected": True,
                "age_seconds": session.age_seconds()
            })

            # Replay scrollback buffer
            history = session.get_history()
            if history:
                self._log(f"[WS] Replaying {len(history)} bytes of history")
                await self._send_json(websocket, {
                    "type": "output",
                    "text": history.decode('utf-8', errors='replace'),
                    "is_replay": True  # Flag to distinguish replay from live
                })

            # Reattach to existing PTY (if still alive)
            if session.pid and self._is_process_alive(session.pid):
                # PTY process still running, reattach
                # (Implementation note: pexpect doesn't support reattaching,
                #  so we'll just continue streaming. The history replay
                #  ensures client has full context.)
                pass
            else:
                # PTY died, mark session as dead
                session.alive = False
                await self.session_store._save_to_db(session)
                await self._send_json(websocket, {
                    "type": "error",
                    "message": "Session process has terminated. Please start a new session."
                })
                return
        else:
            # Session not found or expired
            self._log(f"[WS] Session {session_id} not found or expired")
            session_id = None  # Fall through to new session creation

    # Create new session if no valid reconnection
    if not session_id:
        # Start new Claude process
        self.claude = ClaudeWrapper(...)
        await self.claude.start(self._handle_claude_output)

        # Create session in store
        session_id = await self.session_store.create_session()
        session = await self.session_store.get_session(session_id)
        session.pid = self.claude.pid
        session.rows = 24
        session.cols = 80
        await self.session_store._save_to_db(session)

        # Send session ID to client
        await self._send_json(websocket, {
            "type": "session",
            "session_id": session_id,
            "reconnected": False
        })

    # Store current session ID
    self.current_session_id = session_id

    # Continue with normal connection flow...
```

**Helper method** to check if process is alive:

```python
def _is_process_alive(self, pid: int) -> bool:
    """Check if process with given PID is alive."""
    try:
        os.kill(pid, 0)  # Signal 0 doesn't kill, just checks existence
        return True
    except OSError:
        return False
```

### 3.5 REST API Endpoints

**Location**: `server/rest.py` (new file) or extend `legacy/backend/app.py`

```python
@app.get("/sessions")
async def list_sessions():
    """List all active sessions."""
    sessions = await manager.session_store.list_sessions()

    return {
        "sessions": [
            {
                "id": s.id,
                "created_at": s.created_at,
                "last_activity": s.last_activity,
                "age_seconds": s.age_seconds(),
                "alive": s.alive,
                "pid": s.pid,
                "rows": s.rows,
                "cols": s.cols,
                "history_size": len(s.history),
                "compressed": s.compressed
            }
            for s in sessions
        ]
    }

@app.delete("/sessions/{session_id}")
async def delete_session(session_id: str):
    """Delete a session and cleanup resources."""
    session = await manager.session_store.get_session(session_id)

    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    # Kill Claude process if still running
    if session.pid and manager._is_process_alive(session.pid):
        try:
            os.kill(session.pid, signal.SIGTERM)
        except:
            pass

    # Delete from store
    await manager.session_store.delete_session(session_id)

    return {"status": "deleted", "session_id": session_id}

@app.get("/sessions/{session_id}/history")
async def get_session_history(session_id: str):
    """Get session history (for debugging/export)."""
    history = await manager.session_store.get_history(session_id)

    return {
        "session_id": session_id,
        "history": history.decode('utf-8', errors='replace'),
        "size": len(history)
    }
```

### 3.6 Client-Side Reconnection Logic

**Location**: `legacy/frontend/terminal.js` (modifications)

```javascript
class ClaudeTerminal {
    constructor() {
        this.term = new Terminal({...});
        this.sessionId = localStorage.getItem('claude_session_id');
        this.reconnectAttempts = 0;
        this.maxReconnectAttempts = 10;
    }

    connect() {
        // Build WebSocket URL with session ID if available
        let wsUrl = `ws://${window.location.hostname}:8000/ws`;
        if (this.sessionId) {
            wsUrl += `?session_id=${this.sessionId}`;
        }

        this.ws = new WebSocket(wsUrl);

        this.ws.onmessage = (event) => {
            const data = JSON.parse(event.data);

            if (data.type === 'session') {
                // Store session ID for future reconnections
                this.sessionId = data.session_id;
                localStorage.setItem('claude_session_id', this.sessionId);

                if (data.reconnected) {
                    this.showReconnectNotification(data.age_seconds);
                }
            }
            else if (data.type === 'output') {
                if (data.is_replay) {
                    // Replaying history
                    this.term.clear();
                    this.term.write(data.text);
                } else {
                    // Live output
                    this.term.write(data.text);
                }
            }
        };

        this.ws.onclose = () => {
            // Attempt reconnection with exponential backoff
            if (this.reconnectAttempts < this.maxReconnectAttempts) {
                const delay = Math.min(1000 * Math.pow(2, this.reconnectAttempts), 30000);
                setTimeout(() => this.connect(), delay);
                this.reconnectAttempts++;
            }
        };

        this.ws.onopen = () => {
            this.reconnectAttempts = 0;  // Reset on successful connection
        };
    }

    showReconnectNotification(ageSeconds) {
        const minutes = Math.floor(ageSeconds / 60);
        const message = `Reconnected to session (${minutes}m old)`;

        // Show notification (implementation depends on UI framework)
        console.log(message);
    }
}
```

---

## 4. Edge Cases & Error Handling

### 4.1 Orphaned PTY Processes

**Scenario**: Server crashes, Claude processes left running.

**Solution**:
1. On server startup, scan sessions table for `alive=1`
2. Check if each PID still exists
3. Attempt to reattach or kill orphaned processes
4. Mark sessions as `alive=0` if process dead

```python
async def cleanup_orphaned_sessions():
    """Called on server startup."""
    sessions = await session_store.list_sessions()

    for session in sessions:
        if session.alive and session.pid:
            if not _is_process_alive(session.pid):
                # Process died while server was down
                session.alive = False
                await session_store._save_to_db(session)
                print(f"[CLEANUP] Marked session {session.id} as dead (PID {session.pid})")
```

### 4.2 Corrupted SQLite Database

**Scenario**: Database file corrupted (rare but possible).

**Solution**:
1. Enable SQLite WAL (Write-Ahead Logging) mode for crash recovery
2. Catch `sqlite3.DatabaseError` exceptions
3. Fallback to in-memory mode with warning

```python
def _init_db(self) -> None:
    """Initialize SQLite with WAL mode."""
    try:
        self._db = sqlite3.connect(self.db_path, check_same_thread=False)
        self._db.execute("PRAGMA journal_mode=WAL")  # Enable WAL mode
        self._db.execute("PRAGMA synchronous=NORMAL")  # Faster writes
        # ... create tables
    except sqlite3.DatabaseError as e:
        print(f"[ERROR] Database corrupted: {e}")
        print("[WARN] Falling back to in-memory session storage")
        self.db_path = ":memory:"
        self._db = sqlite3.connect(":memory:")
```

### 4.3 Session History Too Large

**Scenario**: Long-running session accumulates > 50MB of scrollback.

**Solution**:
1. Enforce `max_history_bytes` per session (50MB default)
2. Trim oldest data when limit exceeded (FIFO)
3. Configurable via environment variable

```bash
export MAX_SESSION_HISTORY_MB=100  # Increase to 100MB
```

### 4.4 Multiple Clients Connecting to Same Session

**Scenario**: User opens two browser tabs with same session ID.

**Current behavior**: Single-user mode closes old connection.

**Proposed enhancement**: Allow read-only sharing (future feature).

```python
# Future enhancement (not in initial implementation)
class Session:
    mode: str = "read-write"  # "read-write" or "read-only"
    share_token: Optional[str] = None  # Time-limited sharing token
```

### 4.5 Clock Skew (created_at vs last_activity)

**Scenario**: System clock changed, timestamps invalid.

**Solution**: Use monotonic clock where possible, validate timestamps.

```python
import time

# Use monotonic time for intervals
session.age_seconds = time.monotonic() - session.created_monotonic
```

---

## 5. Performance Optimization

### 5.1 Async SQLite Writes

**Problem**: SQLite writes are blocking (not async-native).

**Solution**: Use `asyncio.to_thread()` for database operations.

```python
async def _save_to_db(self, session: Session) -> None:
    """Save session to SQLite (async wrapper)."""
    await asyncio.to_thread(self._save_to_db_sync, session)

def _save_to_db_sync(self, session: Session) -> None:
    """Synchronous SQLite write."""
    self._db.execute(
        "INSERT OR REPLACE INTO sessions ...",
        (session.id, ...)
    )
    self._db.commit()
```

### 5.2 Batched History Updates

**Problem**: Saving to DB on every output chunk is expensive.

**Solution**: Batch updates every 1 second or 10KB of data.

```python
class SessionStore:
    def __init__(self):
        self._dirty_sessions: set[str] = set()
        self._flush_task: Optional[asyncio.Task] = None

    async def save_output(self, session_id: str, output: bytes) -> None:
        """Append output to session (in-memory)."""
        session = self._sessions[session_id]
        session.append_output(output)
        self._dirty_sessions.add(session_id)
        # Actual DB write happens in flush loop

    async def _flush_loop(self) -> None:
        """Flush dirty sessions to DB every 1 second."""
        while True:
            await asyncio.sleep(1)

            if self._dirty_sessions:
                for session_id in list(self._dirty_sessions):
                    session = self._sessions.get(session_id)
                    if session:
                        await self._save_to_db(session)

                self._dirty_sessions.clear()
```

### 5.3 Compression Tuning

**Current**: Gzip compression with default level (6).

**Optimization**: Use `compresslevel=1` for faster compression (3x faster, ~10% larger).

```python
# Fast compression for real-time updates
self.history = gzip.compress(self.history, compresslevel=1)
```

### 5.4 Database Indexing

**Schema optimization**:
```sql
-- Index for fast session lookup
CREATE INDEX idx_session_id ON sessions(id);

-- Index for cleanup queries
CREATE INDEX idx_last_activity ON sessions(last_activity);

-- Composite index for alive session queries
CREATE INDEX idx_alive_activity ON sessions(alive, last_activity);
```

---

## 6. Implementation Timeline

### Week 3: Core Infrastructure (Days 1-5)

**Day 1-2: Schema Migration & Session Store Integration**
- Add new fields to SQLite schema (backward compatible)
- Write migration script for existing sessions
- Integrate `SessionStore` into `ConnectionManager`
- Unit tests for session CRUD operations

**Day 3-4: PTY Manager Integration**
- Modify `PTYManager` to persist output to `SessionStore`
- Implement batched DB writes (flush loop)
- Add session state updates (PID, alive status)
- Unit tests for output persistence

**Day 5: Cleanup & Edge Cases**
- Implement orphaned session cleanup
- Add database corruption fallback
- Implement history size limits
- Integration tests for edge cases

### Week 4: WebSocket & API (Days 6-10)

**Day 6-7: WebSocket Reconnection Flow**
- Modify `ConnectionManager.connect()` for session reconnection
- Implement history replay on reconnection
- Add reconnection indicators
- Integration tests for reconnection

**Day 8: REST API Endpoints**
- Implement `/sessions` (list)
- Implement `/sessions/{id}` (delete)
- Implement `/sessions/{id}/history` (export)
- API documentation

**Day 9: Client-Side Updates**
- Update `terminal.js` for session ID persistence
- Implement reconnection UI (notifications)
- Add "Clear Session" button
- Mobile UX testing

**Day 10: Documentation & Testing**
- Update README with session persistence features
- End-to-end tests (reconnection scenarios)
- Performance benchmarks (replay latency)
- Code review & polish

---

## 7. Testing Strategy

### 7.1 Unit Tests

**File**: `tests/unit/test_session_store.py`

```python
@pytest.mark.asyncio
async def test_session_persistence():
    """Test session survives across SessionStore instances."""
    store1 = SessionStore(db_path="./test.db")

    # Create session
    session = await store1.create_session()
    await store1.save_output(session.id, b"Hello, world!")

    # Close store
    store1.close()

    # Reopen store (simulates server restart)
    store2 = SessionStore(db_path="./test.db")
    restored = await store2.get_session(session.id)

    assert restored.id == session.id
    assert restored.get_history() == b"Hello, world!"

@pytest.mark.asyncio
async def test_history_compression():
    """Test automatic compression of large histories."""
    store = SessionStore(db_path=":memory:", compression_threshold=100)
    session = await store.create_session()

    # Add 200 bytes (exceeds threshold)
    await store.save_output(session.id, b"x" * 200)

    # Check compression happened
    assert session.compressed is True
    assert len(session.history) < 200  # Compressed size smaller
    assert session.get_history() == b"x" * 200  # Decompresses correctly
```

### 7.2 Integration Tests

**File**: `tests/integration/test_reconnection.py`

```python
@pytest.mark.asyncio
async def test_websocket_reconnection():
    """Test WebSocket reconnection with history replay."""
    client = TestClient(app)

    # Initial connection
    with client.websocket_connect("/ws") as ws1:
        # Get session ID
        msg = ws1.receive_json()
        assert msg["type"] == "session"
        session_id = msg["session_id"]

        # Send some input
        ws1.send_json({"type": "input", "text": "echo hello\n"})

        # Receive output
        output = ws1.receive_json()
        assert "hello" in output["text"]

    # Reconnect with same session ID
    with client.websocket_connect(f"/ws?session_id={session_id}") as ws2:
        # Check reconnection message
        msg = ws2.receive_json()
        assert msg["type"] == "session"
        assert msg["reconnected"] is True

        # Check history replay
        replay = ws2.receive_json()
        assert replay["type"] == "output"
        assert replay["is_replay"] is True
        assert "hello" in replay["text"]
```

### 7.3 Performance Benchmarks

**File**: `tests/performance/test_session_replay.py`

```python
@pytest.mark.benchmark
async def test_large_history_replay():
    """Benchmark replay of 10MB session history."""
    store = SessionStore(db_path=":memory:")
    session = await store.create_session()

    # Create 10MB of history
    for _ in range(10_000):
        await store.save_output(session.id, b"x" * 1000)

    # Measure replay time
    start = time.time()
    history = session.get_history()
    elapsed = time.time() - start

    assert len(history) == 10_000_000
    assert elapsed < 2.0  # Should replay in < 2 seconds
```

---

## 8. Configuration

### 8.1 Environment Variables

Add to `.env`:

```bash
# Session Persistence
SQLITE_PATH=./sessions.db                # Path to SQLite database
SESSION_IDLE_TIMEOUT=86400               # 24 hours (in seconds)
SESSION_MAX_HISTORY_MB=50                # Max history per session (MB)
SESSION_CLEANUP_INTERVAL=300             # Cleanup every 5 minutes
SESSION_COMPRESSION_THRESHOLD=10240      # Compress after 10KB

# Performance Tuning
SESSION_BATCH_WRITES=true                # Batch DB writes (1s interval)
SESSION_DB_WAL_MODE=true                 # Enable SQLite WAL mode
```

### 8.2 CLI Commands

```bash
# List sessions
claude-on-the-go sessions

# Delete a session
claude-on-the-go sessions delete <session_id>

# Export session history
claude-on-the-go sessions export <session_id> > history.txt

# Cleanup expired sessions
claude-on-the-go sessions cleanup
```

---

## 9. Success Metrics

### 9.1 Functional Metrics

- [ ] Sessions survive server restarts (100% success rate)
- [ ] Reconnection works within 24 hours of disconnect (95%+ success rate)
- [ ] History replay accurate (no data loss)
- [ ] Session cleanup removes expired sessions (100% coverage)

### 9.2 Performance Metrics

- [ ] Scrollback replay: < 2s for 10MB buffer
- [ ] Database write latency: < 10ms per batch
- [ ] Memory overhead: < 20MB for 100 sessions
- [ ] Compression ratio: > 8:1 for typical terminal output

### 9.3 User Experience Metrics

- [ ] Reconnection feels seamless (no visible lag)
- [ ] Session ID persists in browser (localStorage)
- [ ] Clear UI indicators for reconnection state
- [ ] Mobile keyboard doesn't obstruct reconnection flow

---

## 10. Future Enhancements

### 10.1 Session Sharing (v2.1)

**Feature**: Generate time-limited read-only session URLs.

```python
# Generate share link
share_token = secrets.token_urlsafe(32)
session.share_token = share_token
session.share_expiry = time.time() + 3600  # 1 hour

# Access read-only session
ws://192.168.1.100:8000/ws?share_token=<token>
```

### 10.2 Session Export/Import (v2.2)

**Feature**: Export session to file, import later.

```bash
# Export
claude-on-the-go sessions export abc-123 > session.json

# Import
claude-on-the-go sessions import session.json
```

### 10.3 Session Replay with Timing (v2.5)

**Feature**: Replay session with original timing (like `asciinema`).

```python
@dataclass
class TimedOutput:
    timestamp: float
    data: bytes

# Store timing info
session.timed_history: list[TimedOutput] = []
```

### 10.4 Multi-Session Tabs (v3.0)

**Feature**: Multiple Claude sessions in tabs (like tmux).

```javascript
// Client-side tab management
class SessionTabs {
    tabs: Map<string, ClaudeTerminal> = new Map();

    createTab() {
        const term = new ClaudeTerminal();
        this.tabs.set(term.sessionId, term);
    }
}
```

---

## 11. Migration Guide

### 11.1 For Existing Users

**No action required** - migration is automatic:

1. On server startup, existing in-memory sessions continue working
2. New sessions are created in SQLite
3. On server restart, in-memory sessions are lost (as before), but SQLite sessions persist

### 11.2 For Developers

**Update imports**:

```python
# Before
from session_manager import SessionManager

# After
from core.session_store import SessionStore

# Usage
session_store = SessionStore(db_path='./sessions.db')
```

**Update WebSocket flow**:

```python
# Before
session = session_manager.get_session(session_id)

# After
session = await session_store.get_session(session_id)
history = session.get_history()  # New: replay history
```

---

## 12. Open Questions & Decisions

### 12.1 Cursor Position Tracking

**Question**: Should we track exact cursor position for seamless reconnection?

**Decision**: **No (for MVP)**. Tracking cursor position requires parsing ANSI escape sequences (complex). Instead, rely on scrollback replay to restore visual state. Consider in v2.1 if users request it.

### 12.2 Session Naming

**Question**: Should users be able to name sessions (e.g., "Project X", "Bug Fix")?

**Decision**: **Not in MVP**. Session IDs are auto-generated UUIDs. Add session naming in v2.1 if requested.

### 12.3 Max Active Sessions

**Question**: Should we limit max sessions per user (e.g., 10 sessions)?

**Decision**: **No limit for MVP**. Monitor resource usage in production. Add limit if abuse detected.

### 12.4 Session History Encryption

**Question**: Should session histories be encrypted at rest?

**Decision**: **Not in MVP**. SQLite database is local-only (no cloud sync). Add encryption in v2.2 if cloud sync feature added.

---

## Conclusion

This design provides **full session persistence** for claude-on-the-go, enabling users to disconnect and reconnect without losing their Claude Code CLI session state. Key features:

- **Scrollback buffer persistence** in SQLite with gzip compression
- **Server restart resilience** via disk-backed storage
- **Seamless reconnection** with history replay
- **Configurable timeouts** (default: 24 hours idle, no active timeout)
- **REST API** for session management
- **Mobile-optimized UX** with reconnection indicators

**Implementation**: 2 weeks (Week 3-4)
**Backward compatible**: Yes (legacy sessions continue working)
**Risk**: Low (builds on existing `SessionStore` module)

---

**Next Steps**:
1. Review this design with team
2. Create GitHub issues for each implementation task
3. Begin Week 3 implementation (schema migration)
4. Update ROADMAP.md with session persistence timeline
