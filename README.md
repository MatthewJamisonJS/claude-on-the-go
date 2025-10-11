# Claude-onTheGo

# claude-on-the-go

> **TL;DR**: Run Claude Code CLI from your phone. Your Mac runs `claude`, your phone shows the terminal. WiFi only, no cloud, no data leaks. 🔒

**Quick Start:**
```bash
git clone https://github.com/MatthewJamisonJS/claude-on-the-go.git && cd claude-on-the-go && ./install.sh && ./start.sh
```
📲 Scan the QR code with your phone. Done.

---

<div align="center">

**⭐ Getting value from this? [Sponsor this project](https://github.com/sponsors/MatthewJamisonJS) to keep it awesome.**  
*Core features stay free forever. Sponsors help prioritize new features and keep things maintained.* 💙

</div>

---

## 📱 What Is This?

Access [Claude Code CLI](https://claude.ai/download) from your phone over WiFi. Your Mac runs `claude`, your phone displays the terminal.

**Why people use this:**
- 🛏️ Coding from bed without carrying your laptop
- ⚡ Quick fixes while away from your desk
- 🎉 Showing off Claude on your phone
- 🎨 Actually using that terminal theme you configured

## 🚀 Quick Start

**Requirements:** 🐍 Python 3.8+, 🤖 [Claude Code CLI](https://claude.ai/download), 📡 same WiFi network

```bash
git clone https://github.com/MatthewJamisonJS/claude-on-the-go.git
cd claude-on-the-go
./install.sh
./start.sh
```

📲 Scan the QR code with your phone. That's it.

<details>
<summary><strong>📋 Detailed Installation Steps (if you need them)</strong></summary>

**What `./install.sh` does:**
- ✅ Checks for Python 3 and Claude CLI
- 📦 Creates virtual environment
- 🔌 Installs dependencies
- 🔒 Runs security checks
- ⚙️ Creates config file

**What `./start.sh` does:**
- 🚀 Starts backend (port 8000)
- 🌐 Starts frontend (port 8001)
- 📱 Shows QR code to connect

**Supported systems:**
- 🖥️ Mac/Linux with Python 3.8+
- 📱 Any phone with a modern browser
- 📡 Same WiFi network required

</details>

## ✨ Features

**Core:**
- 💾 Session persistence (survives disconnections)
- 📋 Bidirectional clipboard sync (Mac ↔ Phone)
- 🎨 Terminal theme detection (Ghostty, iTerm2, Alacritty, Kitty, Terminal.app)
- 📱 Mobile-optimized UI with iOS safe area support
- 🔒 Rate limiting and security hardening

**Advanced:**
- ⚡ WebSocket streaming with auto-reconnect
- 🔍 mDNS discovery (no IP addresses needed)
- 🔐 Optional token authentication
- 🏭 Production-ready (60-min stability tested)

<details>
<summary><strong>See all features</strong></summary>

### 🔒 Security
- Rate limiting (10 msg/sec, 100KB/sec)
- Input validation and sanitization
- CSP headers, log redaction
- Optional token auth
- No hardcoded IPs/ports

### 💾 Sessions
- Survive disconnections
- UUID-based IDs (1hr timeout)
- Auto cleanup
- Resume where you left off

### 📋 Clipboard
- Mac → Phone sync
- Phone → Mac sync
- 1-second sync interval (configurable)
- Content hashing prevents loops
- Optional (can disable)

### 🖥️ Terminals
- Ghostty (full parsing)
- iTerm2 (RGB extraction)
- Alacritty (YAML multi-file)
- Kitty (includes support)
- Terminal.app (NSColor/NSFont)
- Warp/Hyper/Windows Terminal (fallback)

### 📱 Mobile
- Responsive sizing
- iOS safe areas
- Smooth scrolling
- Keyboard-aware
- Universal browser support

### 🏭 Production
- 60-min stability tests
- Memory leak detection
- CPU/latency tracking
- Error monitoring
- 90+ stability score

</details>

## How It Works

Your Mac runs `claude` CLI → FastAPI streams it via WebSocket → Your phone displays with xterm.js

<details>
<summary><strong>Technical details</strong></summary>

```
┌─────────────────┐         WiFi         ┌─────────────────┐
│  Your iPhone    │◄──────────────────────│  Your Mac       │
│  [Browser]      │    WebSocket (8000)   │  Claude CLI     │
│  xterm.js       │◄──────────────────────│  PTY Manager    │
└─────────────────┘                       └─────────────────┘
```

- Backend: Python + FastAPI + pexpect
- Frontend: HTML + xterm.js
- Transport: WebSocket with auto-reconnect
- Discovery: mDNS (no IP addresses needed)

</details>

## Session Persistence

Your terminal sessions now persist across:
- **Browser refreshes**: Sessions automatically reconnect
- **Network disconnections**: Full history restored on reconnect
- **Server restarts**: Sessions survive (if using file-based SQLite)

### Features
- **Automatic reconnection**: Sessions restore seamlessly with full scrollback
- **Full history replay**: See your complete terminal history on reconnect
- **Configurable retention**: Sessions last 24 hours idle (configurable)
- **Session management**: REST API to list/delete sessions

### Usage
```bash
# List all sessions
curl http://localhost:8000/sessions

# Get session history
curl http://localhost:8000/sessions/{id}/history

# Delete session
curl -X DELETE http://localhost:8000/sessions/{id}
```

### Configuration

Session persistence is enabled by default with in-memory storage. For persistent storage across server restarts:

```bash
# Set in .env
SQLITE_PATH=./sessions.db       # Enable file-based persistence
SESSION_TIMEOUT_HOURS=24        # Session expiry (default: 24 hours)
MAX_HISTORY_BYTES=52428800      # Max history per session (default: 50MB)
```

## Configuration

<details>
<summary><strong>Optional: Edit `.env` to customize</strong></summary>

```bash
# Security
ENABLE_AUTH=true                # Token authentication
AUTH_TOKEN=your-secret-token    # Your auth token

# Network
BACKEND_PORT=8000               # WebSocket port
FRONTEND_PORT=8001              # HTTP port

# Session Persistence
SQLITE_PATH=:memory:            # Database path (:memory: or file path)
SESSION_TIMEOUT_HOURS=24        # Session expiry (hours)
MAX_HISTORY_BYTES=52428800      # Max history per session (50MB)

# Rate Limiting
RATE_LIMIT_MESSAGES=10          # Max msg/sec
RATE_LIMIT_BYTES=100000         # Max bytes/sec

# Logging
LOG_LEVEL=INFO                  # DEBUG|INFO|WARNING|ERROR
LOG_REDACTION=true              # Redact IPs/tokens

# Features
ENABLE_CLIPBOARD_SYNC=true      # Clipboard sync
CLIPBOARD_SYNC_INTERVAL=1.0     # Sync interval (seconds)
```

</details>

## 🔧 Troubleshooting

**"Claude CLI not found"**  
→ Install from [claude.ai/download](https://claude.ai/download)

**"Can't connect from phone"**  
→ Same WiFi network? Try direct IP instead of `.local`? Check Mac firewall?

**"Connection drops"**  
→ Check logs: `tail -f backend.log frontend.log`

<details>
<summary><strong>More troubleshooting</strong></summary>

**Terminal theme looks weird:**
- Default theme kicks in if yours isn't detected
- See `docs/ADDING_TERMINALS.md` to add support

**Need to check what's running:**
```bash
ps aux | grep claude-on-the-go
lsof -i :8000  # Check backend
lsof -i :8001  # Check frontend
```

**Clean restart:**
```bash
pkill -f "claude-on-the-go"
rm -f .backend.pid .frontend.pid
./start.sh
```

</details>

## Documentation

See `docs/` for:
- Security policy
- Adding terminal parsers
- Technical deep dive

<details>
<summary><strong>Architecture highlights</strong></summary>

**Backend:**
- FastAPI + WebSockets + pexpect
- Flow control (pause at 100KB, resume at 10KB)
- Message batching (30ms window)
- UUID session IDs
- Clipboard monitoring (pbcopy/pbpaste)

**Frontend:**
- xterm.js 5.3+
- DOM renderer (mobile), Canvas (desktop)
- Exponential backoff reconnect (1s→30s)
- Auto-reconnects to existing sessions

**Security:**
- Token bucket rate limiting
- Input size limits (10KB/msg)
- Terminal size validation (1-500 rows/cols)
- CSP + security headers
- Constant-time auth comparison
- Log redaction

**Terminal Parsers:**
- Ghostty, iTerm2, Alacritty, Kitty, Terminal.app
- See `docs/ADDING_TERMINALS.md` for adding more

</details>

## Contributing

PRs welcome for:
- Terminal parsers (`docs/ADDING_TERMINALS.md`)
- Bug fixes
- Docs
- Performance

Read `SECURITY.md` before contributing.

---

## Support This Project

If you're getting value from claude-on-the-go, consider [sponsoring](https://github.com/sponsors/MatthewJamisonJS) to help prioritize features and maintenance. Core functionality stays free forever.

---

## License

MIT - Built for people who want Claude in their pocket.

**Credits:** [Anthropic](https://anthropic.com) • [xterm.js](https://xtermjs.org) • [FastAPI](https://fastapi.tiangolo.com)

---

## Issues & Questions

**Bug or question?** → [Open an issue](https://github.com/MatthewJamisonJS/claude-on-the-go/issues)  
**Security concern?** → [Private report](https://github.com/MatthewJamisonJS/claude-on-the-go/security/advisories/new)  
**Add terminal?** → `docs/ADDING_TERMINALS.md`
