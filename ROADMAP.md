# Development Roadmap

This roadmap tracks the evolution of claude-on-the-go from a proof-of-concept to a production-ready mobile terminal solution.

---

## Current Status: v1.0 (Production Ready)

**Completed Features:**
- FastAPI backend with WebSocket streaming
- xterm.js terminal emulation
- Universal terminal theme support (Ghostty, iTerm2, Alacritty, Kitty, Terminal.app)
- Bidirectional clipboard sync (Mac ↔ Mobile)
- Security hardening (rate limiting, input validation, auth)
- Session persistence (in-memory, survives disconnections)
- mDNS discovery with QR code generation
- 60-minute stability testing (90+ score)
- CI/CD pipeline with automated testing

---

## Week 1-2: v1.0 Polish (Current Sprint)

### Week 1: Security & Documentation
- [x] GPG commit signing setup
- [x] Branch protection rules
- [x] Security policy (SECURITY.md)
- [x] Contributor guidelines (CONTRIBUTING.md)
- [x] Git workflow documentation
- [ ] Performance benchmarks baseline
- [ ] Memory leak detection improvements

### Week 2: Architecture Refactor Planning
- [x] Architecture documentation (ARCHITECTURE.md)
- [x] Directory structure planning (legacy/, core/, server/, client/)
- [ ] Migration strategy for v2.0
- [ ] Backward compatibility testing framework
- [ ] API versioning strategy

---

## Week 3-4: Session Persistence Enhancement

**Goal**: Enable sessions to persist across server restarts with full scrollback buffer recovery.

**Reference**: See [docs/SESSION_PERSISTENCE.md](docs/SESSION_PERSISTENCE.md) for full technical design.

### Week 3: Core Infrastructure (Days 1-5)

#### Day 1-2: Schema Migration & SessionStore Integration
**Tasks:**
- [ ] Add new fields to SQLite schema (pid, alive, cursor_row, cursor_col, flow_control_*)
- [ ] Write backward-compatible migration script
- [ ] Integrate `core/session_store.py` into `legacy/backend/app.py`
- [ ] Replace in-memory SessionManager with SQLite SessionStore
- [ ] Unit tests: Session CRUD operations with SQLite
- [ ] Unit tests: Schema migration (upgrade from v1.0)

**Files Modified:**
- `core/session_store.py` - Add new fields to Session dataclass
- `legacy/backend/app.py` - Replace SessionManager with SessionStore
- `tests/unit/test_session_store.py` - New unit tests

**Success Criteria:**
- Sessions persist to SQLite database
- Server restart doesn't lose sessions
- Migration runs without data loss

---

#### Day 3-4: PTY Manager Output Persistence
**Tasks:**
- [ ] Modify `PTYManager._read_loop()` to persist output to SessionStore
- [ ] Implement batched database writes (flush every 1s or 10KB)
- [ ] Add session state updates (PID, alive status) to PTY lifecycle
- [ ] Implement history size limits (50MB default, trim oldest data)
- [ ] Add gzip compression tuning (compresslevel=1 for speed)
- [ ] Unit tests: Output persistence with compression
- [ ] Unit tests: History size limits and trimming

**Files Modified:**
- `core/pty_manager.py` - Add SessionStore integration
- `core/session_store.py` - Add batched writes, history trimming
- `tests/unit/test_pty_manager.py` - New persistence tests

**Success Criteria:**
- All terminal output saved to SQLite
- Compression activates for buffers > 10KB
- History size capped at 50MB per session
- Database writes don't block PTY I/O

---

#### Day 5: Cleanup & Edge Cases
**Tasks:**
- [ ] Implement orphaned session cleanup (on server startup)
- [ ] Add database corruption fallback (use in-memory if DB corrupt)
- [ ] Enable SQLite WAL mode for crash recovery
- [ ] Add `_is_process_alive()` helper (check PID validity)
- [ ] Implement session expiry with configurable timeout (24h default)
- [ ] Integration tests: Orphaned PTY detection
- [ ] Integration tests: Database corruption recovery

**Files Modified:**
- `core/session_store.py` - Add WAL mode, corruption handling
- `legacy/backend/app.py` - Add startup cleanup routine
- `tests/integration/test_session_cleanup.py` - New tests

**Success Criteria:**
- Orphaned sessions cleaned up on startup
- Database corruption doesn't crash server
- WAL mode prevents most corruption scenarios

---

### Week 4: WebSocket Reconnection & API (Days 6-10)

#### Day 6-7: WebSocket Reconnection Flow
**Tasks:**
- [ ] Modify `ConnectionManager.connect()` to check for existing sessions
- [ ] Implement scrollback buffer replay on reconnection
- [ ] Add `is_replay` flag to output messages (client can distinguish)
- [ ] Add reconnection indicators in WebSocket messages
- [ ] Handle case: session ID provided but session expired
- [ ] Handle case: session ID provided but PTY process died
- [ ] Integration tests: Reconnection with history replay
- [ ] Integration tests: Reconnection after process death

**Files Modified:**
- `legacy/backend/app.py` - Update `ConnectionManager.connect()`
- `legacy/frontend/terminal.js` - Add reconnection handling
- `tests/integration/test_reconnection.py` - New tests

**Success Criteria:**
- Reconnection works with valid session ID
- Full scrollback buffer replayed on reconnect
- Client shows "Reconnecting..." indicator
- Graceful fallback if session expired

---

#### Day 8: REST API Endpoints
**Tasks:**
- [ ] Implement `GET /sessions` - List all sessions
- [ ] Implement `DELETE /sessions/{id}` - Delete session and kill process
- [ ] Implement `GET /sessions/{id}/history` - Export session history
- [ ] Add API documentation (inline docstrings + OpenAPI)
- [ ] Add error handling (404 for missing sessions, etc.)
- [ ] Unit tests: API endpoints
- [ ] API documentation in SESSION_PERSISTENCE.md

**Files Modified:**
- `legacy/backend/app.py` - Add REST endpoints
- `docs/api.md` - New API reference (optional)
- `tests/unit/test_api.py` - New tests

**Success Criteria:**
- `/sessions` returns all active sessions
- `/sessions/{id}` delete kills process and removes DB entry
- `/sessions/{id}/history` exports full scrollback

---

#### Day 9: Client-Side Updates
**Tasks:**
- [ ] Update `terminal.js` to persist session ID in localStorage
- [ ] Add session ID to WebSocket connection query params
- [ ] Implement reconnection notification UI (toast/banner)
- [ ] Add "Clear Session" button to UI (optional)
- [ ] Handle `is_replay` flag (clear terminal before replay)
- [ ] Add loading indicator during history replay
- [ ] Mobile UX testing (reconnection on iOS/Android)

**Files Modified:**
- `legacy/frontend/terminal.js` - Session ID persistence
- `legacy/frontend/index.html` - Add reconnection UI elements
- `legacy/frontend/style.css` - Style reconnection notifications

**Success Criteria:**
- Session ID persists across browser refreshes
- Reconnection feels seamless (< 2s latency)
- UI clearly indicates reconnection state
- Mobile keyboards don't obstruct reconnection flow

---

#### Day 10: Documentation & Testing
**Tasks:**
- [ ] Update README.md with session persistence features
- [ ] Add session persistence to ARCHITECTURE.md
- [ ] Write end-to-end tests (Playwright: reconnection scenarios)
- [ ] Performance benchmarks: Replay latency for 10MB buffer
- [ ] Create demo video showing reconnection flow
- [ ] Code review with team
- [ ] Final polish and bug fixes

**Files Modified:**
- `README.md` - Add session persistence section
- `ARCHITECTURE.md` - Update with new flow diagrams
- `tests/e2e/test_session_reconnection.spec.js` - New E2E tests
- `tests/performance/test_session_replay.py` - New benchmarks

**Success Criteria:**
- All tests passing (unit, integration, E2E)
- Documentation complete and accurate
- Performance meets targets (< 2s replay)
- Ready for production deployment

---

## Week 5-6: v2.0 Modular Refactor

### Week 5: Core Module Extraction
**Tasks:**
- [ ] Move v1.0 to `legacy/` directory (frozen)
- [ ] Extract `claude_wrapper.py` → `core/pty_manager.py` (already done)
- [ ] Extract `session_manager.py` → `core/session_store.py` (already done)
- [ ] Extract `config.py` → `core/config.py`
- [ ] Extract `clipboard_manager.py` → `core/clipboard_sync.py`
- [ ] Write unit tests for all core modules (80%+ coverage)
- [ ] Update imports in legacy to use core modules

**Files Created:**
- `core/config.py` - Environment variable management
- `core/clipboard_sync.py` - Clipboard synchronization
- `tests/unit/test_config.py`
- `tests/unit/test_clipboard_sync.py`

---

### Week 6: Server Module Refactor
**Tasks:**
- [ ] Create `server/` directory
- [ ] Split `app.py` → `server/websocket.py`, `server/rest.py`, `server/middleware.py`
- [ ] Move security components → `server/middleware.py`
- [ ] Create `server/main.py` as entry point
- [ ] Update all imports to use modular structure
- [ ] Integration tests for server modules
- [ ] Ensure `python legacy/server.py` still works (symlink)

**Files Created:**
- `server/websocket.py` - WebSocket handler
- `server/rest.py` - REST API endpoints
- `server/middleware.py` - Security (rate limit, auth, CORS)
- `server/main.py` - FastAPI app initialization

---

## Week 7-8: Client Modernization

### Week 7: Web Components & PWA
**Tasks:**
- [ ] Create `client/` directory with modern structure
- [ ] Port `terminal.js` to Web Components
- [ ] Create TerminalView, ConnectionStatus, SessionList components
- [ ] Add PWA manifest.json
- [ ] Implement service worker for offline mode
- [ ] Add "Add to Home Screen" prompt (iOS/Android)
- [ ] Mobile gesture improvements (pinch zoom, swipe navigation)

---

### Week 8: Session History Viewer
**Tasks:**
- [ ] Design session history UI (list of past sessions)
- [ ] Implement session replay (with original timing, like asciinema)
- [ ] Add search/filter for session history
- [ ] Export session to text/HTML/JSON
- [ ] Mobile-optimized session browser
- [ ] E2E tests for session history features

---

## Week 9-10: Integrations

### Week 9: Notifications
**Tasks:**
- [ ] Create `integrations/notifications.py`
- [ ] Implement Pushover integration (Claude prompts → mobile push)
- [ ] Implement ntfy integration (open source alternative)
- [ ] Implement Telegram bot integration
- [ ] Add notification settings UI
- [ ] Test on iOS/Android

---

### Week 10: CLI & Tools
**Tasks:**
- [ ] Create `cli/` directory with Click/Typer
- [ ] Implement `claude-on-the-go start` command
- [ ] Implement `claude-on-the-go stop` command
- [ ] Implement `claude-on-the-go sessions` command
- [ ] Implement `claude-on-the-go qr` command
- [ ] Implement `claude-on-the-go logs` command (tail logs)
- [ ] Add bash/zsh completion scripts

---

## Month 3-4: Advanced Features

### Session Sharing (Week 11-12)
- [ ] Time-limited read-only session URLs
- [ ] QR code generation for sharing
- [ ] Session permission system (read/write/admin)
- [ ] Audit log for shared sessions

### Multi-Session Support (Week 13-14)
- [ ] Multiple terminal tabs (like tmux)
- [ ] Session switching UI
- [ ] Session groups/workspaces
- [ ] Session templates (e.g., "Django Dev", "React Build")

### Voice Input (Week 15-16)
- [ ] Web Speech API integration
- [ ] Voice commands (e.g., "run tests", "git status")
- [ ] Custom command mapping
- [ ] Accessibility improvements

---

## Month 5-6: Production Hardening

### Performance Optimization (Week 17-18)
- [ ] WebSocket compression (permessage-deflate)
- [ ] Lazy loading for large histories
- [ ] Virtual scrolling for terminal output
- [ ] Database query optimization (indexes)
- [ ] Caching layer (Redis, optional)

### Security Audit (Week 19-20)
- [ ] Third-party security audit
- [ ] Penetration testing
- [ ] Rate limiting improvements
- [ ] End-to-end encryption (optional, for cloud version)
- [ ] OWASP Top 10 compliance

### Monitoring & Observability (Week 21-22)
- [ ] Prometheus metrics export
- [ ] Grafana dashboard templates
- [ ] Error tracking (Sentry integration)
- [ ] Performance profiling tools
- [ ] Health check endpoints

---

## Long-term Vision (Month 7+)

### Native Mobile App (Month 7-8)
- [ ] Capacitor wrapper for iOS/Android
- [ ] Native keyboard integration
- [ ] Biometric authentication (Touch ID, Face ID)
- [ ] Background session sync
- [ ] App Store deployment

### Hosted Service (Month 9-10)
- [ ] Multi-tenant architecture
- [ ] User authentication (OAuth, SSO)
- [ ] Payment integration (Stripe)
- [ ] Cloud session storage (S3/GCS)
- [ ] CDN for static assets

### Enterprise Features (Year 2+)
- [ ] Team collaboration (multiple users per session)
- [ ] RBAC (role-based access control)
- [ ] SAML/LDAP integration
- [ ] Compliance certifications (SOC 2, GDPR)
- [ ] On-premise deployment support

---

## Success Metrics

### Technical Metrics
- [ ] 90+ Lighthouse PWA score
- [ ] < 50ms terminal echo latency (LAN)
- [ ] < 2s session reconnection time
- [ ] 80%+ test coverage (unit + integration)
- [ ] 99.9% uptime (for hosted service)

### User Metrics
- [ ] 1,000 GitHub stars (community validation)
- [ ] 100 daily active users (product-market fit)
- [ ] 10% mobile app conversion rate
- [ ] < 5% churn rate (monthly)

### Business Metrics
- [ ] $300 revenue target (100 app sales at $2.99)
- [ ] 5 active contributors (sustainability)
- [ ] 10 corporate users (enterprise market validation)

---

## Version History

- **v0.1** (2025-09-01): Initial proof-of-concept
- **v0.5** (2025-09-15): Basic WebSocket streaming working
- **v0.8** (2025-09-30): Terminal theme detection, clipboard sync
- **v1.0** (2025-10-10): Production-ready release
- **v1.1** (2025-10-25): Session persistence (planned)
- **v2.0** (2025-11-30): Modular refactor (planned)
- **v2.5** (2026-01-31): PWA + native app (planned)
- **v3.0** (2026-04-30): Hosted service (planned)

---

## Contributing

This roadmap is a living document. Suggestions and PRs welcome!

**Priority labels:**
- **P0**: Critical (blocks release)
- **P1**: High (affects UX significantly)
- **P2**: Medium (nice to have)
- **P3**: Low (future consideration)

**How to contribute:**
1. Pick an unchecked task from current sprint
2. Create GitHub issue with task details
3. Submit PR with implementation
4. Update this roadmap (check off task)

---

**Last Updated**: 2025-10-10
**Next Review**: 2025-10-17 (weekly sprint planning)
