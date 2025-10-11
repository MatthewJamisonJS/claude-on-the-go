#!/bin/bash
# Run WebSocket reconnection integration and performance tests

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

echo "=========================================="
echo "WebSocket Reconnection Test Suite"
echo "=========================================="
echo ""

# Check if backend is running
if ! curl -s http://localhost:8000/ > /dev/null 2>&1; then
    echo "ERROR: Backend is not running on port 8000"
    echo "Please start the backend first:"
    echo "  cd $PROJECT_ROOT/legacy/backend"
    echo "  python app.py"
    echo ""
    exit 1
fi

echo "✓ Backend is running"
echo ""

# Activate virtual environment if it exists
if [ -f "$PROJECT_ROOT/venv/bin/activate" ]; then
    echo "Activating virtual environment..."
    source "$PROJECT_ROOT/venv/bin/activate"
fi

# Install test dependencies if needed
echo "Checking test dependencies..."
pip install -q pytest pytest-asyncio websockets psutil 2>/dev/null || true
echo ""

# Run integration tests
echo "=========================================="
echo "Running Integration Tests"
echo "=========================================="
echo ""

cd "$SCRIPT_DIR"

if [ "$1" == "integration" ] || [ -z "$1" ]; then
    echo "Running integration tests..."
    python -m pytest integration/test_reconnection.py -v -s
    echo ""
fi

# Run performance tests
if [ "$1" == "performance" ] || [ -z "$1" ]; then
    echo "=========================================="
    echo "Running Performance Tests"
    echo "=========================================="
    echo ""
    python performance/test_replay_speed.py
fi

echo ""
echo "=========================================="
echo "Test suite complete!"
echo "=========================================="
