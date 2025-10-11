"""
Integration tests for Session Management API workflow

Tests full workflow across all endpoints:
1. Create session (via WebSocket)
2. List sessions
3. Get history
4. Delete session
5. Verify deletion
"""

import pytest
import asyncio
import json
import httpx
from unittest.mock import Mock, AsyncMock, patch
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../backend'))

from app import app, manager
from session_manager import SessionManager
from claude_wrapper import ClaudeWrapper


@pytest.fixture
def client():
    """Create test client."""
    return httpx.Client(app=app, base_url="http://testserver")


@pytest.fixture
def clean_manager():
    """Reset manager state before each test."""
    # Store original state
    original_session_manager = manager.session_manager

    # Create fresh session manager
    manager.session_manager = SessionManager(session_timeout=3600)

    yield manager

    # Restore original state
    manager.session_manager = original_session_manager


class TestFullWorkflow:
    """Test complete session lifecycle."""

    def test_full_session_lifecycle(self, client, clean_manager):
        """
        Test full workflow:
        1. Create mock session
        2. List sessions (should have 1)
        3. Get history
        4. Delete session
        5. List sessions (should have 0)
        """
        # Setup: Create a mock session
        mock_claude = Mock(spec=ClaudeWrapper)
        mock_claude.process = Mock()
        mock_claude.process.pid = 9999
        mock_claude.is_alive = Mock(return_value=True)
        mock_claude.stop = AsyncMock()

        session_id = clean_manager.session_manager.create_session(
            claude_wrapper=mock_claude,
            rows=40,
            cols=120
        )

        # Step 1: List sessions - should have 1
        response = client.get("/sessions")
        assert response.status_code == 200

        data = response.json()
        assert len(data["sessions"]) == 1
        session = data["sessions"][0]
        assert session["id"] == session_id
        assert session["pid"] == 9999
        assert session["rows"] == 40
        assert session["cols"] == 120
        assert session["alive"] == True

        # Step 2: Get history
        response = client.get(f"/sessions/{session_id}/history")
        assert response.status_code == 200

        data = response.json()
        assert data["session_id"] == session_id
        assert "PID: 9999" in data["history"]
        assert "40x120" in data["history"]

        # Step 3: Delete session
        with patch('os.kill'):  # Mock os.kill to avoid actual process operations
            response = client.delete(f"/sessions/{session_id}")
            assert response.status_code == 200

            data = response.json()
            assert data["status"] == "deleted"
            assert data["session_id"] == session_id

        # Step 4: Verify deletion - list sessions should be empty
        response = client.get("/sessions")
        assert response.status_code == 200

        data = response.json()
        assert len(data["sessions"]) == 0

        # Step 5: Verify session no longer accessible
        response = client.get(f"/sessions/{session_id}/history")
        assert response.status_code == 404

        response = client.delete(f"/sessions/{session_id}")
        assert response.status_code == 404

    def test_multiple_sessions_management(self, client, clean_manager):
        """Test managing multiple sessions."""
        # Create multiple mock sessions
        session_ids = []

        for i in range(3):
            mock_claude = Mock(spec=ClaudeWrapper)
            mock_claude.process = Mock()
            mock_claude.process.pid = 10000 + i
            mock_claude.is_alive = Mock(return_value=True)
            mock_claude.stop = AsyncMock()

            session_id = clean_manager.session_manager.create_session(
                claude_wrapper=mock_claude,
                rows=24 + i,
                cols=80 + i
            )
            session_ids.append(session_id)

        # List all sessions
        response = client.get("/sessions")
        assert response.status_code == 200

        data = response.json()
        assert len(data["sessions"]) == 3

        # Verify each session has correct data
        for i, session in enumerate(data["sessions"]):
            assert session["id"] in session_ids
            assert session["pid"] >= 10000
            assert session["pid"] <= 10002

        # Delete middle session
        with patch('os.kill'):
            response = client.delete(f"/sessions/{session_ids[1]}")
            assert response.status_code == 200

        # Verify only 2 sessions remain
        response = client.get("/sessions")
        assert response.status_code == 200

        data = response.json()
        assert len(data["sessions"]) == 2

        # Verify deleted session is gone
        remaining_ids = {s["id"] for s in data["sessions"]}
        assert session_ids[1] not in remaining_ids
        assert session_ids[0] in remaining_ids
        assert session_ids[2] in remaining_ids

    def test_delete_nonexistent_session(self, client, clean_manager):
        """Test deleting a session that doesn't exist."""
        fake_id = "fake-session-12345"

        response = client.delete(f"/sessions/{fake_id}")
        assert response.status_code == 404
        assert "Session not found" in response.json()["detail"]

    def test_get_history_nonexistent_session(self, client, clean_manager):
        """Test getting history for a session that doesn't exist."""
        fake_id = "fake-session-12345"

        response = client.get(f"/sessions/{fake_id}/history")
        assert response.status_code == 404
        assert "Session not found" in response.json()["detail"]

    def test_session_metadata_accuracy(self, client, clean_manager):
        """Test that session metadata is accurate across endpoints."""
        # Create session with specific dimensions
        mock_claude = Mock(spec=ClaudeWrapper)
        mock_claude.process = Mock()
        mock_claude.process.pid = 55555
        mock_claude.is_alive = Mock(return_value=True)
        mock_claude.stop = AsyncMock()

        session_id = clean_manager.session_manager.create_session(
            claude_wrapper=mock_claude,
            rows=100,
            cols=200
        )

        # Verify metadata in list endpoint
        response = client.get("/sessions")
        assert response.status_code == 200

        session = response.json()["sessions"][0]
        assert session["pid"] == 55555
        assert session["rows"] == 100
        assert session["cols"] == 200

        # Verify metadata in history endpoint
        response = client.get(f"/sessions/{session_id}/history")
        assert response.status_code == 200

        data = response.json()
        assert "PID: 55555" in data["history"]
        assert "100x200" in data["history"]

    def test_concurrent_operations(self, client, clean_manager):
        """Test that concurrent operations don't corrupt state."""
        # Create session
        mock_claude = Mock(spec=ClaudeWrapper)
        mock_claude.process = Mock()
        mock_claude.process.pid = 77777
        mock_claude.is_alive = Mock(return_value=True)
        mock_claude.stop = AsyncMock()

        session_id = clean_manager.session_manager.create_session(
            claude_wrapper=mock_claude
        )

        # Perform multiple reads concurrently (simulated)
        responses = []
        for _ in range(5):
            response = client.get("/sessions")
            responses.append(response)

            response = client.get(f"/sessions/{session_id}/history")
            responses.append(response)

        # All reads should succeed
        for response in responses:
            assert response.status_code == 200

        # Final delete should work
        with patch('os.kill'):
            response = client.delete(f"/sessions/{session_id}")
            assert response.status_code == 200


class TestErrorHandling:
    """Test error handling and edge cases."""

    def test_invalid_session_id_format(self, client, clean_manager):
        """Test that invalid session IDs are handled gracefully."""
        # These should all return 404 since session doesn't exist
        invalid_ids = [
            "",
            "   ",
            "../../../etc/passwd",
            "<script>alert('xss')</script>",
            "null",
            "undefined"
        ]

        for invalid_id in invalid_ids:
            # URL encode the ID for the request
            import urllib.parse
            encoded_id = urllib.parse.quote(invalid_id, safe='')

            response = client.get(f"/sessions/{encoded_id}/history")
            assert response.status_code == 404

            response = client.delete(f"/sessions/{encoded_id}")
            assert response.status_code == 404

    def test_delete_session_with_dead_process(self, client, clean_manager):
        """Test deleting session where process is already dead."""
        mock_claude = Mock(spec=ClaudeWrapper)
        mock_claude.process = Mock()
        mock_claude.process.pid = 88888
        mock_claude.is_alive = Mock(return_value=False)  # Process dead
        mock_claude.stop = AsyncMock()

        session_id = clean_manager.session_manager.create_session(
            claude_wrapper=mock_claude
        )

        # Delete should still succeed
        response = client.delete(f"/sessions/{session_id}")
        assert response.status_code == 200

        # Wrapper stop should still be called
        mock_claude.stop.assert_called_once()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
