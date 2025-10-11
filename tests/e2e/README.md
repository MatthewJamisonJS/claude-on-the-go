# E2E Tests for Client Persistence

## Overview
End-to-end tests for frontend session persistence features including localStorage, reconnection UI, and session management.

## Running Tests

### Manual Browser Tests
1. Start the backend server:
   ```bash
   cd /Users/wwjd_._/Code/claude-on-the-go/legacy/backend
   python server.py
   ```

2. Open the test page in a browser:
   ```bash
   open tests/e2e/test_client_persistence.html
   ```

3. Tests will run automatically and display results

### Testing Real Reconnection
1. Open the main application: `http://localhost:8080`
2. Open browser DevTools (Console tab)
3. Check that session ID is saved:
   ```javascript
   localStorage.getItem('claude_session_id')
   ```
4. Refresh the page (Cmd+R or F5)
5. Check console for reconnection logs:
   ```
   [SESSION] Loaded session ID from storage: <uuid>
   [WS] Connecting with session ID: <uuid>
   [SESSION] Received session ID: <uuid>, reconnected: true
   ```
6. Verify toast notification appears if reconnected

### Testing on Mobile
1. Connect mobile device to same WiFi
2. Open `http://<your-local-ip>:8080`
3. Interact with terminal
4. Close browser tab (don't force quit app)
5. Reopen browser tab
6. Session should reconnect with history

## Test Coverage

### localStorage Tests
- [x] localStorage API availability
- [x] Save session ID
- [x] Retrieve session ID
- [x] Clear session ID
- [x] Session ID persists across page navigation
- [x] Session ID format validation (UUID)

### UI Component Tests
- [x] Toast notification elements exist
- [x] Loading overlay elements exist

### Integration Tests (Manual)
- [ ] Session ID sent in WebSocket URL
- [ ] Reconnection notification displays
- [ ] History replay clears terminal first
- [ ] Loading indicator shows during replay
- [ ] Clear session button works
- [ ] Pinch-to-zoom still works on mobile

## Success Criteria
- All automated tests pass
- Session persists across page refreshes
- Toast notifications work on mobile
- No blocking of terminal keyboard
- iOS safe area handled correctly

## Known Issues
- None yet

## Future Enhancements
- Add Playwright automated tests
- Add visual regression tests
- Add performance tests for large history replay
