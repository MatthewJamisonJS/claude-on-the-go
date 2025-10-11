# Session Management REST API Examples

## Overview
The Session Management REST API provides endpoints for listing, inspecting, and deleting Claude Code sessions.

## Endpoints

### GET /sessions
List all active sessions with metadata.

**Request:**
```bash
curl http://localhost:8000/sessions
```

**Response (200 OK):**
```json
{
  "sessions": [
    {
      "id": "a1b2c3d4-5678-90ab-cdef-1234567890ab",
      "pid": 12345,
      "created_at": 1697654321.123,
      "last_activity": 1697654521.456,
      "age_seconds": 200.333,
      "alive": true,
      "rows": 24,
      "cols": 80
    }
  ]
}
```

**Response (empty):**
```json
{
  "sessions": []
}
```

---

### DELETE /sessions/{session_id}
Delete a session and cleanup resources (kills Claude process).

**Request:**
```bash
curl -X DELETE http://localhost:8000/sessions/a1b2c3d4-5678-90ab-cdef-1234567890ab
```

**Response (200 OK):**
```json
{
  "status": "deleted",
  "session_id": "a1b2c3d4-5678-90ab-cdef-1234567890ab"
}
```

**Response (404 Not Found):**
```json
{
  "detail": "Session not found"
}
```

---

### GET /sessions/{session_id}/history
Export session history (terminal output).

**Request:**
```bash
curl http://localhost:8000/sessions/a1b2c3d4-5678-90ab-cdef-1234567890ab/history
```

**Response (200 OK):**
```json
{
  "session_id": "a1b2c3d4-5678-90ab-cdef-1234567890ab",
  "history": "Session a1b2c3d4-5678-90ab-cdef-1234567890ab history not available in legacy mode\nSession info:\n- PID: 12345\n- Age: 200s\n- Terminal size: 24x80\n- Alive: True\n",
  "size_bytes": 156,
  "note": "Full history tracking requires SessionStore integration"
}
```

**Response (404 Not Found):**
```json
{
  "detail": "Session not found"
}
```

---

## Error Handling

All endpoints properly handle:
- **404**: Session not found
- **404**: Session store not available
- **500**: Internal server errors (logged)

---

## Testing

### Manual Testing
```bash
# Start server
cd legacy && python server.py

# In another terminal
python legacy/tests/manual_test_api.py
```

### Example Workflow
```bash
# 1. List sessions
curl http://localhost:8000/sessions

# 2. Get session history
curl http://localhost:8000/sessions/<session-id>/history

# 3. Delete session
curl -X DELETE http://localhost:8000/sessions/<session-id>

# 4. Verify deletion
curl http://localhost:8000/sessions
```

---

## Integration with WebSocket

Sessions are created via WebSocket connections (`/ws` endpoint).
The REST API provides management capabilities for those sessions.

**Typical flow:**
1. Client connects via WebSocket → Session created
2. Client disconnects → Session persists
3. Management API lists/inspects/deletes sessions
4. Client reconnects → Can resume same session

---

## Security Notes

- No authentication required (relies on network isolation)
- Process termination uses SIGTERM (graceful)
- Session IDs are UUIDs (not guessable)
- History endpoint limits output size

---

## Future Enhancements

- Add session history export to file
- Add session pause/resume endpoints
- Add session metadata update (rows/cols)
- Add session sharing (read-only tokens)
