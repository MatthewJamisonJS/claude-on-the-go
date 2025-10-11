# Claude-onTheGo Test Suite

## Test Categories

### 1. REST API Tests (NEW)
Session Management REST API unit and integration tests.

### 2. Stability Tests
Long-running session stability testing for memory leaks and performance degradation.

### 3. Integration Tests
WebSocket reconnection with scrollback history replay, session persistence, and PTY lifecycle.

### 4. Performance Tests
History replay speed benchmarks and memory usage analysis.

## Quick Start

```bash
# Install dependencies
pip install pytest pytest-asyncio websockets psutil

# Start the backend
cd legacy/backend
python app.py

# Run all reconnection tests (in another terminal)
cd legacy/tests
./run_reconnection_tests.sh

# Or run specific test suites:
./run_reconnection_tests.sh integration   # Integration tests only
./run_reconnection_tests.sh performance   # Performance tests only
```

## Test Details

### REST API Tests

Tests for Session Management REST API (GET /sessions, DELETE /sessions/{id}, GET /sessions/{id}/history).

**Test structure:**
- `unit/test_session_api.py` - Unit tests with mocking (12 tests)
- `integration/test_api_workflow.py` - Full workflow tests (9 tests)
- `manual_test_api.py` - Manual testing against live server

**Run unit tests:**
```bash
cd legacy/tests
pytest unit/test_session_api.py -v
```

**Run integration tests:**
```bash
cd legacy/tests
pytest integration/test_api_workflow.py -v
```

**Run manual tests (recommended):**
```bash
# Start server first
cd legacy && python server.py

# In another terminal
python legacy/tests/manual_test_api.py
```

**Pass Criteria:**
- All endpoints return correct status codes (200, 404)
- DELETE endpoint terminates processes
- GET endpoints return valid JSON
- Error handling works correctly
- Full workflow: create → list → delete → verify

---

### 60-Minute Stability Test

Tests long-running session stability for memory leaks, performance degradation, and reliability.

**Run test:**
```bash
python3 test_stability.py
```

The test will run for 60 minutes and report:
- Message throughput
- Latency statistics (min/avg/max/p95)
- Memory usage and growth
- CPU usage
- Error rate
- Overall stability score

**Pass Criteria:**
- Stability score ≥ 90/100
- Average latency < 100ms
- Memory growth < 100MB
- Errors < 10

### Integration Tests

Tests WebSocket reconnection with scrollback history replay.

**Test cases:**
1. Successful reconnection with history replay
2. Reconnection after PTY death (graceful error)
3. Multiple reconnections to same session
4. Expired session handling
5. History replay order verification

**Run tests:**
```bash
python -m pytest integration/test_reconnection.py -v -s
```

**Pass Criteria:**
- All reconnection scenarios handled correctly
- History replayed with `is_replay` flag
- Graceful fallback for dead/expired sessions
- No data corruption

### Performance Tests

Benchmarks history replay speed and memory usage.

**Test cases:**
1. 1MB history replay (target: < 5s)
2. 10MB history replay (target: < 2s)
3. Compressed history replay (target: < 3s)

**Run tests:**
```bash
python performance/test_replay_speed.py
```

**Pass Criteria:**
- 10MB replay in < 2s
- Memory growth < 50MB during replay
- Compressed replay comparable to uncompressed

## Quick Test (Development)

For faster testing during development, edit `test_stability.py` and change:

```python
test_duration = 5 * 60  # 5 minutes instead of 60
```

## Continuous Integration

To run all tests in CI:

```bash
# Start backend in background
cd legacy/backend
python app.py &
BACKEND_PID=$!

# Wait for backend to start
sleep 2

# Run tests
cd ../tests
./run_reconnection_tests.sh

# Cleanup
kill $BACKEND_PID
```
