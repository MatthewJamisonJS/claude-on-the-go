# Quick Test Guide - Session Persistence

## Quick Start (5 minutes)

### 1. Start Backend
```bash
cd /Users/wwjd_._/Code/claude-on-the-go/legacy/backend
python server.py
```

Wait for: `[APP] Claude-onTheGo backend starting...`

### 2. Open Frontend
Open in browser: http://localhost:8080

### 3. Verify Session Persistence

**In Browser Console (F12 > Console):**

```javascript
// Check if session ID is saved
localStorage.getItem('claude_session_id')
// Should return: "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"

// Check terminal instance
window.claudeTerminal
// Should return: ClaudeTerminal object

// Test clear session
window.claudeTerminal.clearSession()
// Should: clear terminal, start new session, show toast
```

### 4. Test Reconnection

1. Type something in terminal: `ls`
2. Wait for output
3. Refresh page (Cmd+R / F5)
4. Watch for green toast notification: "Reconnected to session (Xs old)"
5. Check console logs for reconnection messages

### 5. Test on Mobile (Optional)

1. Find your local IP:
   ```bash
   ifconfig | grep "inet " | grep -v 127.0.0.1
   ```

2. Open on phone: `http://<your-ip>:8080`

3. Use terminal, then close browser

4. Reopen browser - should reconnect

## Automated Tests

### Run localStorage Tests
```bash
open /Users/wwjd_._/Code/claude-on-the-go/tests/e2e/test_client_persistence.html
```

**Expected Result:** All tests pass (green checkmarks)

## Visual Verification

### Toast Notification
- ✅ Appears in top-right corner
- ✅ Green background with black text
- ✅ Shows session age correctly
- ✅ Auto-hides after 3 seconds
- ✅ Doesn't block keyboard on mobile

### Status Bar
- ✅ Shows "Connected" in green
- ✅ Shows "Connecting..." in orange
- ✅ Shows "Disconnected" in red
- ✅ Shows "Reconnecting in Xs..." in orange

## Troubleshooting

### Session ID Not Saving
**Check:** Browser in Private/Incognito mode?
**Fix:** Use regular browser window

### Toast Not Appearing
**Check:** Elements exist in DOM?
```javascript
document.getElementById('reconnect-toast')
document.getElementById('reconnect-message')
```
**Fix:** Clear cache and reload

### Reconnection Not Working
**Check:** Backend logs for session ID
**Check:** Console logs for WebSocket URL
**Fix:** Ensure backend supports session_id query param

### Backend Errors
**Check:** Python dependencies installed?
```bash
cd /Users/wwjd_._/Code/claude-on-the-go
pip install -r requirements.txt
```

## Debug Commands

```javascript
// Check session state
console.log('Session ID:', localStorage.getItem('claude_session_id'));
console.log('Terminal:', window.claudeTerminal);
console.log('Connected:', window.claudeTerminal.connected);
console.log('WS URL:', window.claudeTerminal.wsUrl);

// Manually trigger toast
window.claudeTerminal.showToast('Test message', 3000);

// Check DOM elements
console.log('Toast:', document.getElementById('reconnect-toast'));
console.log('Overlay:', document.getElementById('loading-overlay'));

// Clear and reconnect
window.claudeTerminal.clearSession();
```

## Success Indicators

When everything works correctly, you should see:

**Console Logs (Initial Connection):**
```
[APP] Initializing Claude terminal...
[INIT] Initial terminal fit...
[INIT] Terminal sized to 24x80
[WS] Connecting to: ws://localhost:8000/ws
[WS] Connected
[SESSION] Received session ID: abc123..., reconnected: false
[SESSION] Saved session ID to storage: abc123...
```

**Console Logs (After Refresh):**
```
[APP] Initializing Claude terminal...
[SESSION] Loaded session ID from storage: abc123...
[WS] Connecting with session ID: abc123...
[WS] Connected
[SESSION] Received session ID: abc123..., reconnected: true
[TOAST] Showing: Reconnected to session (5s old)
```

**Visual:**
- Green "Connected" badge in status bar
- Green toast notification (if reconnected)
- Terminal displays previous history (if backend supports)

## Next Steps

After verifying basic functionality:

1. Run full manual test checklist:
   ```bash
   open /Users/wwjd_._/Code/claude-on-the-go/tests/e2e/MANUAL_TEST_CHECKLIST.md
   ```

2. Test on mobile devices (iOS + Android)

3. Test edge cases (network loss, backend restart, etc.)

---

**Need Help?**
- Check console for error messages
- Check backend logs for session issues
- Review implementation summary: `TRACK_E_IMPLEMENTATION_SUMMARY.md`
