# Migration Guide: v1.0 → v1.1

## What's New in v1.1

Version 1.1 introduces **session persistence**, allowing your terminal sessions to survive:
- Browser refreshes
- Network disconnections
- Server restarts (with file-based SQLite)

### Key Features Added

1. **SessionStore** (`core/session_store.py`)
   - SQLite-based session persistence
   - Automatic compression for large histories
   - Batched writes for performance
   - Automatic cleanup of expired sessions

2. **PTYManager Integration** (`core/pty_manager.py`)
   - Automatic output persistence
   - Session state tracking (PID, alive status)
   - Terminal resize tracking

3. **REST API** (new endpoints)
   - `GET /sessions` - List all sessions
   - `GET /sessions/{id}/history` - Get session history
   - `DELETE /sessions/{id}` - Delete session

4. **Client-Side** (localStorage integration)
   - Automatic session ID storage
   - Reconnection with history replay
   - Visual reconnection indicators

## Breaking Changes

**None!** Version 1.1 is fully backward compatible with v1.0.

Existing deployments will continue to work without modification. Session persistence uses in-memory storage by default.

## Migration Steps

### Step 1: Update Code

```bash
cd claude-on-the-go
git pull origin main
```

### Step 2: Install Dependencies

No new dependencies required. All session persistence is built with stdlib.

```bash
# Optional: Reinstall to ensure everything is up-to-date
pip install -r requirements.txt
```

### Step 3: Configure Session Persistence (Optional)

To enable file-based persistence (sessions survive server restarts):

```bash
# Edit .env or set environment variables
export SQLITE_PATH=./sessions.db
export SESSION_TIMEOUT_HOURS=24
export MAX_HISTORY_BYTES=52428800
```

Default configuration (if not set):
- `SQLITE_PATH=:memory:` - In-memory only (no file persistence)
- `SESSION_TIMEOUT_HOURS=24` - Sessions expire after 24 hours idle
- `MAX_HISTORY_BYTES=52428800` - Max 50MB history per session

### Step 4: Restart Server

```bash
./start.sh
```

Or if using systemd:

```bash
sudo systemctl restart claude-on-the-go
```

### Step 5: Verify Upgrade

Check that session persistence is working:

```bash
# List sessions (should return empty list on first run)
curl http://localhost:8000/sessions

# Connect from browser
# Refresh the page - session should reconnect with full history
```

## Configuration Reference

### Environment Variables (New in v1.1)

| Variable | Default | Description |
|----------|---------|-------------|
| `SQLITE_PATH` | `:memory:` | Path to SQLite database (`:memory:` for RAM-only) |
| `SESSION_TIMEOUT_HOURS` | `24` | Hours before session expires |
| `MAX_HISTORY_BYTES` | `52428800` | Max history bytes per session (50MB) |
| `ENABLE_COMPRESSION` | `true` | Auto-compress large histories |
| `COMPRESSION_THRESHOLD` | `10000` | Compress when history exceeds this (bytes) |

### REST API Endpoints (New in v1.1)

#### List All Sessions
```bash
GET /sessions

Response:
{
  "sessions": [
    {
      "id": "uuid-here",
      "created_at": 1696723200.0,
      "last_activity": 1696726800.0,
      "age_seconds": 3600,
      "rows": 24,
      "cols": 80,
      "history_size": 12345,
      "compressed": false,
      "pid": 1234,
      "alive": true
    }
  ]
}
```

#### Get Session History
```bash
GET /sessions/{session_id}/history

Response: (binary data)
Complete terminal history for the session
```

#### Delete Session
```bash
DELETE /sessions/{session_id}

Response:
{
  "success": true,
  "message": "Session deleted"
}
```

## Database Schema

If using file-based persistence, the SQLite schema is:

```sql
CREATE TABLE sessions (
    id TEXT PRIMARY KEY,
    created_at REAL NOT NULL,
    last_activity REAL NOT NULL,
    rows INTEGER NOT NULL,
    cols INTEGER NOT NULL,
    history BLOB,
    compressed INTEGER NOT NULL,

    -- New in v1.1
    pid INTEGER,
    alive INTEGER DEFAULT 1,
    window_title TEXT,
    cursor_row INTEGER DEFAULT 0,
    cursor_col INTEGER DEFAULT 0,
    flow_control_paused INTEGER DEFAULT 0,
    flow_control_buffer_size INTEGER DEFAULT 0,
    max_history_bytes INTEGER DEFAULT 52428800
);
```

**Note**: Existing v1.0 databases (if any) will be automatically migrated with new columns added.

## Performance Considerations

### Memory Usage

- **In-memory mode**: ~20MB for 100 active sessions
- **File-based mode**: ~5MB RAM + disk space for histories

### Disk Usage

With file-based persistence:
- ~10-50KB per session (metadata)
- Variable history size (up to `MAX_HISTORY_BYTES` per session)
- Compression reduces size by ~70% for text

Example: 100 sessions with 10MB average history each = ~300MB disk (with compression)

### Write Performance

- Batched writes every 1 second (configurable)
- ~2ms overhead per output write
- SQLite WAL mode for better concurrency

## Troubleshooting

### Issue: Sessions not persisting across restarts

**Solution**: Ensure `SQLITE_PATH` is set to a file path, not `:memory:`

```bash
export SQLITE_PATH=./sessions.db
```

### Issue: Database locked errors

**Solution**: SQLite uses WAL mode by default, but if issues persist:

```bash
# Check for stale lock files
rm -f ./sessions.db-wal ./sessions.db-shm

# Restart server
./start.sh
```

### Issue: High disk usage

**Solution**: Reduce history size limit or enable compression

```bash
export MAX_HISTORY_BYTES=10485760  # 10MB instead of 50MB
export COMPRESSION_THRESHOLD=5000   # Compress sooner
```

### Issue: Sessions expire too quickly

**Solution**: Increase timeout

```bash
export SESSION_TIMEOUT_HOURS=72  # 3 days instead of 24 hours
```

## Rollback Instructions

If you need to rollback to v1.0:

```bash
# Checkout v1.0 tag
git checkout v1.0

# Restart server
./start.sh
```

**Note**: Session data will be lost on rollback (no backward compatibility).

## Testing Your Upgrade

### Manual Testing

1. **Connect from browser**
   - Open http://localhost:8001
   - Run a command: `echo "test persistence"`

2. **Refresh the page**
   - Session should reconnect automatically
   - Previous output should be visible

3. **Check REST API**
   ```bash
   # List sessions
   curl http://localhost:8000/sessions

   # Should show your active session
   ```

4. **Test cleanup** (optional)
   ```bash
   # Set short timeout for testing
   export SESSION_TIMEOUT_HOURS=0.01  # ~36 seconds

   # Wait 1 minute, then check
   curl http://localhost:8000/sessions
   # Old sessions should be cleaned up
   ```

### Automated Testing

Run the test suite:

```bash
# Unit tests
pytest tests/unit/

# Integration tests
pytest tests/integration/

# E2E tests (requires server running)
pytest tests/e2e/

# Performance benchmarks
python tests/performance/benchmarks.py
```

## Support

If you encounter issues during migration:

1. **Check logs**: `tail -f backend.log frontend.log`
2. **Open an issue**: https://github.com/MatthewJamisonJS/claude-on-the-go/issues
3. **Discussion forum**: https://github.com/MatthewJamisonJS/claude-on-the-go/discussions

## Summary

✅ **No breaking changes** - v1.1 is fully backward compatible
✅ **Zero-config upgrade** - Works out of the box with in-memory storage
✅ **Optional file persistence** - Set `SQLITE_PATH` to enable
✅ **Automatic migration** - Existing databases auto-upgraded
✅ **Performance tested** - Benchmarks included in test suite

**Estimated migration time**: 5-10 minutes

---

*Last updated: 2025-10-10*
*Version: 1.1.0*
