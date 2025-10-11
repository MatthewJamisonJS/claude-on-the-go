"""
Unit tests for Session Management REST API

Tests each endpoint in isolation with mocked dependencies.
"""

import pytest
import httpx
from unittest.mock import Mock, AsyncMock, patch
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../backend'))

from app import app, manager


@pytest.fixture
def client():
    """Create test client."""
    return httpx.Client(app=app, base_url="http://testserver")


@pytest.fixture
def mock_session():
    """Create mock session object."""
    session = Mock()
    session.id = "test-session-123"
    session.pid = 12345
    session.age_seconds = Mock(return_value=120.0)
    session.last_activity = 1234567890.0
    session.rows = 24
    session.cols = 80

    # Mock claude_wrapper
    session.claude_wrapper = Mock()
    session.claude_wrapper.is_alive = Mock(return_value=True)
    session.claude_wrapper.stop = AsyncMock()

    return session


class TestListSessions:
    """Test GET /sessions endpoint."""

    def test_list_sessions_success(self, client, mock_session):
        """Test listing sessions returns 200 with valid data."""
        # Mock session_manager.list_sessions()
        with patch.object(manager.session_manager, 'list_sessions') as mock_list:
            mock_list.return_value = {
                "test-session-123": {
                    "id": "test-session-123",
                    "pid": 12345,
                    "age_seconds": 120.0,
                    "last_activity": 1234567890.0,
                    "is_alive": True,
                    "rows": 24,
                    "cols": 80
                }
            }

            response = client.get("/sessions")

            assert response.status_code == 200
            data = response.json()
            assert "sessions" in data
            assert len(data["sessions"]) == 1

            session = data["sessions"][0]
            assert session["id"] == "test-session-123"
            assert session["pid"] == 12345
            assert session["age_seconds"] == 120.0
            assert session["alive"] == True
            assert session["rows"] == 24
            assert session["cols"] == 80

    def test_list_sessions_empty(self, client):
        """Test listing sessions when no sessions exist."""
        with patch.object(manager.session_manager, 'list_sessions') as mock_list:
            mock_list.return_value = {}

            response = client.get("/sessions")

            assert response.status_code == 200
            data = response.json()
            assert "sessions" in data
            assert len(data["sessions"]) == 0

    def test_list_sessions_no_manager(self, client):
        """Test listing sessions when session_manager not available."""
        # Temporarily remove session_manager
        original_manager = manager.session_manager
        delattr(manager, 'session_manager')

        try:
            response = client.get("/sessions")
            assert response.status_code == 200
            data = response.json()
            assert data["sessions"] == []
        finally:
            # Restore session_manager
            manager.session_manager = original_manager


class TestDeleteSession:
    """Test DELETE /sessions/{session_id} endpoint."""

    def test_delete_session_success(self, client, mock_session):
        """Test deleting an active session returns 200."""
        session_id = "test-session-123"

        with patch.object(manager.session_manager, 'get_session') as mock_get, \
             patch.object(manager.session_manager, 'destroy_session') as mock_destroy, \
             patch('os.kill') as mock_kill:

            mock_get.return_value = mock_session

            response = client.delete(f"/sessions/{session_id}")

            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "deleted"
            assert data["session_id"] == session_id

            # Verify process was killed
            mock_kill.assert_called_once_with(12345, pytest.approx(15, abs=1))  # SIGTERM

            # Verify wrapper was stopped
            mock_session.claude_wrapper.stop.assert_called_once()

            # Verify session was destroyed
            mock_destroy.assert_called_once_with(session_id)

    def test_delete_session_not_found(self, client):
        """Test deleting non-existent session returns 404."""
        session_id = "nonexistent-session"

        with patch.object(manager.session_manager, 'get_session') as mock_get:
            mock_get.return_value = None

            response = client.delete(f"/sessions/{session_id}")

            assert response.status_code == 404
            data = response.json()
            assert "Session not found" in data["detail"]

    def test_delete_session_process_already_dead(self, client, mock_session):
        """Test deleting session when process already dead."""
        session_id = "test-session-123"
        mock_session.claude_wrapper.is_alive = Mock(return_value=False)

        with patch.object(manager.session_manager, 'get_session') as mock_get, \
             patch.object(manager.session_manager, 'destroy_session') as mock_destroy:

            mock_get.return_value = mock_session

            response = client.delete(f"/sessions/{session_id}")

            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "deleted"

            # Verify session was still destroyed
            mock_destroy.assert_called_once_with(session_id)

    def test_delete_session_no_manager(self, client):
        """Test deleting session when session_manager not available."""
        session_id = "test-session-123"

        # Temporarily remove session_manager
        original_manager = manager.session_manager
        delattr(manager, 'session_manager')

        try:
            response = client.delete(f"/sessions/{session_id}")
            assert response.status_code == 404
            data = response.json()
            assert "Session store not available" in data["detail"]
        finally:
            # Restore session_manager
            manager.session_manager = original_manager


class TestGetSessionHistory:
    """Test GET /sessions/{session_id}/history endpoint."""

    def test_get_history_success(self, client, mock_session):
        """Test getting session history returns 200 with data."""
        session_id = "test-session-123"

        with patch.object(manager.session_manager, 'get_session') as mock_get:
            mock_get.return_value = mock_session

            response = client.get(f"/sessions/{session_id}/history")

            assert response.status_code == 200
            data = response.json()
            assert data["session_id"] == session_id
            assert "history" in data
            assert "size_bytes" in data
            assert "note" in data

            # Verify history contains session info
            assert "PID: 12345" in data["history"]
            assert "Age: 120s" in data["history"]
            assert "24x80" in data["history"]

    def test_get_history_not_found(self, client):
        """Test getting history for non-existent session returns 404."""
        session_id = "nonexistent-session"

        with patch.object(manager.session_manager, 'get_session') as mock_get:
            mock_get.return_value = None

            response = client.get(f"/sessions/{session_id}/history")

            assert response.status_code == 404
            data = response.json()
            assert "Session not found" in data["detail"]

    def test_get_history_no_manager(self, client):
        """Test getting history when session_manager not available."""
        session_id = "test-session-123"

        # Temporarily remove session_manager
        original_manager = manager.session_manager
        delattr(manager, 'session_manager')

        try:
            response = client.get(f"/sessions/{session_id}/history")
            assert response.status_code == 404
            data = response.json()
            assert "Session store not available" in data["detail"]
        finally:
            # Restore session_manager
            manager.session_manager = original_manager

    def test_get_history_dead_process(self, client, mock_session):
        """Test getting history when claude process is dead."""
        session_id = "test-session-123"
        mock_session.claude_wrapper.is_alive = Mock(return_value=False)

        with patch.object(manager.session_manager, 'get_session') as mock_get:
            mock_get.return_value = mock_session

            response = client.get(f"/sessions/{session_id}/history")

            assert response.status_code == 200
            data = response.json()
            assert "Alive: False" in data["history"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
