# Manual Test Checklist - Frontend Session Persistence

## Prerequisites
- [ ] Backend server running on port 8000
- [ ] Frontend accessible at http://localhost:8080
- [ ] Browser DevTools Console open

## Test 1: Initial Connection
1. [ ] Open http://localhost:8080 in browser
2. [ ] Wait for "Connected" status in status bar
3. [ ] Open DevTools Console
4. [ ] Check for log: `[SESSION] Loaded session ID from storage: <uuid>` OR no session ID
5. [ ] Check for log: `[SESSION] Received session ID: <uuid>, reconnected: false`
6. [ ] Run in console: `localStorage.getItem('claude_session_id')`
7. [ ] Verify UUID is returned

**Expected**: Session ID saved to localStorage

## Test 2: Page Refresh (Same Session)
1. [ ] With terminal open, type: `ls`
2. [ ] Wait for output
3. [ ] Note the session ID from localStorage
4. [ ] Press Cmd+R (or F5) to refresh page
5. [ ] Check console for: `[WS] Connecting with session ID: <same-uuid>`
6. [ ] Check console for: `[SESSION] Received session ID: <uuid>, reconnected: true`
7. [ ] Verify green toast appears: "Reconnected to session (Xs old)"
8. [ ] Verify terminal history is restored (if backend supports it)

**Expected**: Same session ID, reconnection notification shown

## Test 3: Toast Notification Visibility
1. [ ] Refresh page to trigger reconnection
2. [ ] Observe toast notification in top-right corner
3. [ ] Verify toast is below status bar
4. [ ] Verify toast doesn't block terminal input
5. [ ] Verify toast auto-hides after 3 seconds
6. [ ] Check toast on mobile (if available):
   - [ ] Toast spans full width with margins
   - [ ] Toast doesn't block keyboard
   - [ ] Toast respects safe areas (iPhone notch)

**Expected**: Toast visible, non-intrusive, mobile-friendly

## Test 4: Loading Overlay (Future - requires backend)
Note: This test requires backend support for history replay (Track D)

1. [ ] Refresh page with large session history
2. [ ] Verify loading overlay appears briefly
3. [ ] Verify spinner animates smoothly
4. [ ] Verify message "Restoring session..." displays
5. [ ] Verify overlay disappears after history loaded

**Expected**: Loading indicator shows during replay

## Test 5: Clear Session
1. [ ] Open browser console
2. [ ] Check current session ID: `localStorage.getItem('claude_session_id')`
3. [ ] Run: `window.claudeTerminal.clearSession()`
4. [ ] Verify toast shows: "Started new session"
5. [ ] Verify terminal cleared
6. [ ] Verify new session ID in localStorage (different from before)
7. [ ] Verify connection status shows "Connected"

**Expected**: New session started, old history cleared

## Test 6: Multiple Tabs (Single-User Mode)
1. [ ] Open http://localhost:8080 in Tab 1
2. [ ] Wait for connection
3. [ ] Open http://localhost:8080 in Tab 2
4. [ ] Observe Tab 1 disconnects (expected behavior)
5. [ ] Verify both tabs have same session ID in localStorage
6. [ ] Close Tab 2
7. [ ] Refresh Tab 1
8. [ ] Verify Tab 1 reconnects to same session

**Expected**: Single-user mode enforced, session ID persists

## Test 7: localStorage Disabled (Graceful Degradation)
1. [ ] Open browser in Private/Incognito mode (or disable localStorage)
2. [ ] Open http://localhost:8080
3. [ ] Check console for warnings about localStorage
4. [ ] Verify terminal still works (no crashes)
5. [ ] Verify reconnection still attempted
6. [ ] Refresh page
7. [ ] Verify new session created (no persistence)

**Expected**: Graceful fallback, no errors

## Test 8: Mobile Safari (iOS)
1. [ ] Open http://<local-ip>:8080 on iPhone
2. [ ] Verify connection works
3. [ ] Check session ID: Open Safari DevTools via Mac
4. [ ] Interact with terminal (type `ls`)
5. [ ] Close Safari tab completely
6. [ ] Reopen tab to same URL
7. [ ] Verify reconnection toast appears
8. [ ] Verify toast positioned correctly (respects notch)
9. [ ] Verify pinch-to-zoom still works

**Expected**: Mobile reconnection works, UI adapts to iOS

## Test 9: Mobile Chrome (Android)
1. [ ] Open http://<local-ip>:8080 on Android
2. [ ] Verify connection works
3. [ ] Interact with terminal
4. [ ] Close Chrome (swipe away from recent apps)
5. [ ] Reopen Chrome
6. [ ] Verify reconnection works
7. [ ] Verify toast notification visible

**Expected**: Android reconnection works

## Test 10: Long-Running Session
1. [ ] Start session and interact with terminal
2. [ ] Leave browser tab open for 5+ minutes
3. [ ] Type in terminal again
4. [ ] Refresh page
5. [ ] Verify reconnection shows correct age: "Reconnected to session (5m 23s old)"

**Expected**: Session age calculated correctly

## Regression Tests

### Terminal Functionality
- [ ] Terminal input still works
- [ ] Terminal output renders correctly
- [ ] ANSI colors display properly
- [ ] Cursor positioning works
- [ ] Scrollback works
- [ ] Terminal resize works
- [ ] Copy/paste works

### UI/UX
- [ ] Status bar shows connection state
- [ ] Pinch-to-zoom works on mobile
- [ ] No performance degradation
- [ ] No visual glitches or flickering

### Error Handling
- [ ] Backend crash: graceful reconnection
- [ ] Network loss: reconnection with backoff
- [ ] Invalid session ID: creates new session

## Success Criteria
- [ ] All tests pass
- [ ] No console errors
- [ ] Mobile UX verified on iOS + Android
- [ ] Session persistence robust across scenarios
- [ ] Ready for production: YES / NO

## Notes
Record any issues or observations:

---
