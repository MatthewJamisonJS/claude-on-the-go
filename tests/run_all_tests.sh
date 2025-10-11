#!/bin/bash
#
# Run All Tests for claude-on-the-go
#
# This script runs the complete test suite including:
# - Unit tests
# - Integration tests
# - E2E tests
# - Performance benchmarks

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

echo "========================================"
echo "Claude-on-the-Go Test Suite"
echo "========================================"
echo ""

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Change to project root
cd "$PROJECT_ROOT"

# Check if virtual environment is activated
if [[ -z "$VIRTUAL_ENV" ]]; then
    echo -e "${YELLOW}Warning: Virtual environment not activated${NC}"
    echo "Activating venv..."
    if [[ -f "venv/bin/activate" ]]; then
        source venv/bin/activate
    else
        echo -e "${RED}Error: venv not found. Run ./install.sh first${NC}"
        exit 1
    fi
fi

# Install test dependencies if needed
echo "Checking test dependencies..."
pip install -q pytest pytest-asyncio websockets aiohttp 2>/dev/null || true

echo ""
echo "========================================"
echo "1. Running Unit Tests"
echo "========================================"
pytest tests/unit/ -v --tb=short || {
    echo -e "${RED}❌ Unit tests failed${NC}"
    exit 1
}
echo -e "${GREEN}✅ Unit tests passed${NC}"

echo ""
echo "========================================"
echo "2. Running Integration Tests"
echo "========================================"
pytest tests/integration/ -v --tb=short || {
    echo -e "${RED}❌ Integration tests failed${NC}"
    exit 1
}
echo -e "${GREEN}✅ Integration tests passed${NC}"

echo ""
echo "========================================"
echo "3. Running E2E Tests"
echo "========================================"
echo -e "${YELLOW}Note: E2E tests require server to be running${NC}"
echo "Checking if server is running on port 8000..."

if ! curl -s http://localhost:8000 > /dev/null 2>&1; then
    echo -e "${YELLOW}Server not running. Skipping E2E tests.${NC}"
    echo "To run E2E tests:"
    echo "  1. Start server: ./start.sh"
    echo "  2. Run E2E tests: pytest tests/e2e/"
else
    pytest tests/e2e/ -v --tb=short || {
        echo -e "${RED}❌ E2E tests failed${NC}"
        exit 1
    }
    echo -e "${GREEN}✅ E2E tests passed${NC}"
fi

echo ""
echo "========================================"
echo "4. Running Performance Benchmarks"
echo "========================================"
python tests/performance/benchmarks.py || {
    echo -e "${RED}❌ Benchmarks failed${NC}"
    exit 1
}
echo -e "${GREEN}✅ Benchmarks completed${NC}"

echo ""
echo "========================================"
echo "Test Suite Summary"
echo "========================================"
echo -e "${GREEN}✅ All tests passed!${NC}"
echo ""
echo "Test coverage:"
echo "  - Unit tests: core/session_store.py, core/pty_manager.py"
echo "  - Integration tests: PTY + SessionStore integration"
echo "  - E2E tests: Full workflow (create → disconnect → reconnect → delete)"
echo "  - Performance: Session creation, persistence overhead, replay latency"
echo ""
echo "Ready for v1.1 release!"
