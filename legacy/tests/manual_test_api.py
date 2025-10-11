#!/usr/bin/env python3
"""
Manual test script for Session Management REST API

Run this with the server running:
1. Start server: cd legacy && python server.py
2. Run tests: python tests/manual_test_api.py
"""

import requests
import json
import time
import sys

BASE_URL = "http://localhost:8000"


def test_list_sessions():
    """Test GET /sessions"""
    print("\n[TEST] GET /sessions")
    response = requests.get(f"{BASE_URL}/sessions")
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")
    return response.status_code == 200


def test_delete_session(session_id):
    """Test DELETE /sessions/{session_id}"""
    print(f"\n[TEST] DELETE /sessions/{session_id}")
    response = requests.delete(f"{BASE_URL}/sessions/{session_id}")
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")
    return response.status_code == 200


def test_get_history(session_id):
    """Test GET /sessions/{session_id}/history"""
    print(f"\n[TEST] GET /sessions/{session_id}/history")
    response = requests.get(f"{BASE_URL}/sessions/{session_id}/history")
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")
    return response.status_code == 200


def test_not_found():
    """Test 404 responses"""
    print("\n[TEST] 404 Not Found")

    fake_id = "fake-session-12345"

    # Test DELETE nonexistent
    response = requests.delete(f"{BASE_URL}/sessions/{fake_id}")
    print(f"DELETE /sessions/{fake_id}: {response.status_code}")
    assert response.status_code == 404, "Should return 404"

    # Test GET history nonexistent
    response = requests.get(f"{BASE_URL}/sessions/{fake_id}/history")
    print(f"GET /sessions/{fake_id}/history: {response.status_code}")
    assert response.status_code == 404, "Should return 404"

    print("404 tests passed!")
    return True


def test_workflow():
    """Test full workflow"""
    print("\n" + "="*60)
    print("FULL WORKFLOW TEST")
    print("="*60)

    # Step 1: List sessions
    print("\nStep 1: List existing sessions")
    response = requests.get(f"{BASE_URL}/sessions")
    sessions_before = response.json()["sessions"]
    print(f"Found {len(sessions_before)} session(s)")

    if sessions_before:
        session_id = sessions_before[0]["id"]
        print(f"Using session: {session_id}")

        # Step 2: Get history
        print("\nStep 2: Get session history")
        test_get_history(session_id)

        # Step 3: Delete session
        print("\nStep 3: Delete session")
        test_delete_session(session_id)

        # Step 4: Verify deletion
        print("\nStep 4: Verify deletion")
        response = requests.get(f"{BASE_URL}/sessions")
        sessions_after = response.json()["sessions"]
        print(f"Sessions remaining: {len(sessions_after)}")

        # Verify session is gone
        assert session_id not in [s["id"] for s in sessions_after], "Session should be deleted"
        print("Deletion verified!")
    else:
        print("No sessions available to test. Start a WebSocket connection first.")

    return True


def main():
    """Run all tests"""
    try:
        print("Testing Session Management REST API")
        print(f"Base URL: {BASE_URL}")

        # Check if server is running
        try:
            response = requests.get(f"{BASE_URL}/")
            print(f"\nServer status: {response.json()}")
        except requests.ConnectionError:
            print("\nERROR: Server not running!")
            print("Start server with: cd legacy && python server.py")
            return 1

        # Run tests
        tests = [
            ("List Sessions", test_list_sessions),
            ("404 Handling", test_not_found),
            ("Full Workflow", test_workflow),
        ]

        passed = 0
        failed = 0

        for name, test_func in tests:
            try:
                print(f"\n{'='*60}")
                print(f"Running: {name}")
                print('='*60)
                if test_func():
                    passed += 1
                    print(f"\n[PASS] {name}")
                else:
                    failed += 1
                    print(f"\n[FAIL] {name}")
            except Exception as e:
                failed += 1
                print(f"\n[ERROR] {name}: {e}")

        print(f"\n{'='*60}")
        print("SUMMARY")
        print('='*60)
        print(f"Passed: {passed}")
        print(f"Failed: {failed}")
        print('='*60)

        return 0 if failed == 0 else 1

    except KeyboardInterrupt:
        print("\n\nTest interrupted by user")
        return 1


if __name__ == "__main__":
    sys.exit(main())
