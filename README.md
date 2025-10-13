# claude-on-the-go

Control your Mac's `claude` CLI from your phone. Because sometimes you just want to code from the couch.

Use Claude on your iPhone, Android, or any device with a browser - while your Mac does the heavy lifting. No cloud sync, no data leaks, just your local network keeping things fast and private.

claude-on-the-go lets you use the [Claude Code CLI](https://claude.ai/download) from your mobile device. Your Mac runs the `claude` process, and your phone displays the terminal over WiFi.

Perfect for:
- 🛏️ Coding from bed without lugging your laptop
- ⚡ Quick fixes while away from your desk
- 🎉 Showing off Claude to friends on your phone
- 🎨 Actually using that sweet terminal theme you spent hours configuring😅

## Quick Start

### Local Network (Same WiFi)

```bash
git clone https://github.com/MatthewJamisonJS/claude-on-the-go.git
cd claude-on-the-go
./install.sh
./start.sh
```

📲 Scan the QR code with your phone's camera → instant access!

### Remote Access (From Anywhere)

```bash
# Step 1: Download and install Tailscale
# macOS: https://tailscale.com/download/mac
# Linux: https://tailscale.com/download/linux

# Step 2: Run setup script
./scripts/tailscale-setup.sh

# Step 3: From your phone's terminal app (Blink Shell, Termius, iSH)
ssh your-username@100.101.102.103
claude "help me refactor this code"
```

Both methods work independently - pick what fits your situation.

## What's New in v1.3

**Remote Access Option:** Connect from anywhere using SSH + Tailscale - no port forwarding or cloud services needed. Download Tailscale from the [official website](https://tailscale.com/download), then run `./scripts/tailscale-setup.sh` for automated configuration with daemon verification and error recovery. Complements the existing WebSocket approach: use local WiFi (WebSocket) for fastest latency when home, SSH + Tailscale when away. **Comparison:** WebSocket = 5-15ms latency, browser-based, same WiFi only | SSH+Tailscale = 20-50ms latency, works anywhere, survives network roaming, zero maintenance.

## Requirements

🖥️ **Mac/Linux:**
- 🐍 Python 3.8+
- 🤖 [Claude Code CLI](https://claude.ai/download) installed
- 📡 Same WiFi network for Mac and phone (local access)

📱 **Mobile Device:**
- 🌐 Any modern browser (Safari, Chrome, Firefox, etc.)
- 📡 Same WiFi network as your Mac (local access)
- OR a terminal app like [Blink Shell](https://blink.sh/), [Termius](https://termius.com/), or [iSH](https://ish.app/) (remote access)

## Installation

```bash
git clone https://github.com/MatthewJamisonJS/claude-on-the-go.git
cd claude-on-the-go
./install.sh
```

The installer will:
- ✅ Check for Python 3 and Claude CLI
- 📦 Create a virtual environment
- 🔌 Install dependencies
- 🔒 Run security checks
- ⚙️ Create configuration file

## Usage

### Local WiFi Access

```bash
./start.sh
```

📲 You'll see a beautiful QR code - scan it with your phone's camera and you're connected!

### Remote Access Setup

Want to access your Mac's `claude` CLI when you're NOT on the same WiFi? See [Remote Access Guide](docs/REMOTE_ACCESS.md) for detailed instructions.

**Quick version:**

1. **On your Mac (one-time setup):**
   ```bash
   # First, download and install Tailscale
   # Visit: https://tailscale.com/download/mac

   # Then run automated setup
   ./scripts/tailscale-setup.sh

   # Configure claude-on-the-go for remote access (required for browser UI)
   cd claude-on-the-go
   echo "HOST=0.0.0.0" >> .env
   echo "ALLOWED_ORIGINS=http://$(tailscale ip -4):8001,http://localhost:8001" >> .env

   # Or manual setup (after installing Tailscale)
   sudo systemsetup -setremotelogin on
   sudo tailscale up
   tailscale ip -4  # Note this IP
   ```

2. **On your iPhone:**
   - Install Tailscale app from App Store
   - Login with same account as Mac
   - Install a terminal app (Blink Shell recommended)

3. **Use Claude:**
   ```bash
   # Connect via SSH
   ssh your-mac-username@100.101.102.103

   # Then use Claude directly (Option A - Simplest)
   claude "what's the weather in Tokyo?"

   # OR start browser UI (Option B - Visual interface)
   cd claude-on-the-go && ./start.sh
   # Then visit http://100.101.102.103:8001 in your phone's browser
   ```

**When to use what:**

| Scenario | Method | Why |
|----------|--------|-----|
| Same WiFi, want browser UI | Local WebSocket (current setup) | Fastest, QR code convenience |
| Away from home, need access | SSH + Tailscale | Works anywhere, no port forwarding |
| Unstable network (train/plane) | `mosh` over Tailscale | Survives connection drops |

## Features

### Security
- 🚦 Rate limiting to prevent DoS attacks (10 msg/sec, 100KB/sec)
- ✅ Input validation and sanitization
- 🛡️ Content Security Policy (CSP) headers
- 🔐 Log redaction for sensitive data
- 🎫 Optional token authentication
- 🚫 No hardcoded IPs or ports

### Reliability
- 🔄 Sessions survive disconnections and reconnect seamlessly
- 🆔 UUID-based session IDs with 1-hour timeout
- 🧹 Automatic session cleanup
- ⏮️ Resume coding exactly where you left off

### Convenience
- 🖥️→📱 Copy on Mac → automatically syncs to phone
- 📱→🖥️ Copy on phone → automatically syncs to Mac
- ⚡ Configurable sync interval (default 1 second)
- 🔄 Content hashing prevents sync loops
- ⚙️ Can be disabled via config

### Terminal Theme Support
Fully implemented parsers:
- ✅ Ghostty - Complete theme and font parsing
- ✅ iTerm2 - Binary plist with RGB color extraction
- ✅ Alacritty - YAML config with multiple file support
- ✅ Kitty - Key-value config with include directives
- ✅ Terminal.app - NSColor/NSFont parsing (best-effort)

Partial support (default theme fallback):
- ⏳ Warp
- ⏳ Hyper
- ⏳ Windows Terminal

🎨 Can't find your terminal? Uses a clean default theme.

### Mobile Optimizations
- 📐 Responsive terminal sizing
- 📲 iOS safe area support (handles notch/home indicator)
- 🌊 Smooth scrolling with momentum
- ⌨️ Keyboard-aware layout
- 🌍 Works on ANY phone browser
- 📋 Real-time clipboard sync with your Mac

### Stability Testing
- ⏱️ 60-minute stability testing with live metrics
- 🔍 Memory leak detection and monitoring
- 📊 CPU and latency tracking
- 🚨 Error rate monitoring
- 📈 Stability scoring (90+/100 passing criteria)

## Architecture

```
┌─────────────────┐ WiFi ┌─────────────────┐
│ Your iPhone     │◄──────────────────────│ Your Mac        │
│                 │                       │                 │
│ [Safari/Chrome] │ WebSocket (8000)      │ Claude Process  │
│ Frontend (8001) │◄──────────────────────│ Backend (8000)  │
│                 │                       │                 │
│ xterm.js        │                       │ pexpect + PTY   │
│ renders         │                       │ controls        │
│ terminal        │                       │ claude CLI      │
└─────────────────┘                       └─────────────────┘

Remote Access (SSH + Tailscale):
┌─────────────────┐       ┌─────────────────┐
│ iPhone Terminal │──SSH──│ Your Mac        │
│ (Blink/Termius) │Tailscale│ SSH Server    │
│                 │ VPN   │ claude CLI      │
└─────────────────┘       └─────────────────┘
```

- Backend (Python + FastAPI) spawns `claude` CLI
- Frontend (HTML + xterm.js) renders terminal
- WebSocket streams I/O between them
- mDNS lets you use `.local` domains (no IP addresses!)
- **OR** bypass the stack entirely with SSH over Tailscale for remote access

### Project Structure

```
legacy/         - v1.0 architecture (frozen, maintained for compatibility)
core/           - Business logic (PTY manager, session store, config)
server/         - FastAPI WebSocket + REST API
client/         - Modern web client + PWA
integrations/   - Notifications, Tailscale, QR codes
cli/            - Command-line interface
docs/           - Documentation
scripts/        - Setup and utility scripts
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for detailed documentation.

## Configuration

Edit `.env` to customize (all optional):

```bash
# Security
ENABLE_AUTH=true           # Require token authentication
AUTH_TOKEN=your-secret-token  # Set your auth token

# Network
BACKEND_PORT=8000          # Backend WebSocket port
FRONTEND_PORT=8001         # Frontend HTTP port

# Rate Limiting
RATE_LIMIT_MESSAGES=10     # Max messages per second
RATE_LIMIT_BYTES=100000    # Max bytes per second

# Logging
LOG_LEVEL=INFO             # DEBUG, INFO, WARNING, ERROR
LOG_REDACTION=true         # Redact IPs/tokens from logs

# Features
ENABLE_CLIPBOARD_SYNC=true # Enable clipboard synchronization
CLIPBOARD_SYNC_INTERVAL=1.0 # Clipboard check interval (seconds)
```

## Troubleshooting

### Claude CLI Not Found?
📥 Install it from [https://claude.ai/download](https://claude.ai/download)

### Can't Connect from Phone?
- ✅ Make sure you're on the same WiFi network
- 🔗 Try the direct IP URL instead of `.local`
- 🔥 Check firewall settings on your Mac

### Terminal Theme Not Detected?
🔍 Your terminal config wasn't detected. To add support:
- 📖 Check `docs/ADDING_TERMINALS.md`
- 🎯 Or just use the default theme (it's pretty good!)

### Remote Access Not Working?
See [docs/REMOTE_ACCESS.md](docs/REMOTE_ACCESS.md) for detailed troubleshooting.

### Logs
📝 Check `backend.log` and `frontend.log` for errors:

```bash
tail -f backend.log
tail -f frontend.log
```

## Documentation

- [docs/SECURITY.md](docs/SECURITY.md) - Security policy and best practices
- [docs/REMOTE_ACCESS.md](docs/REMOTE_ACCESS.md) - Remote access setup and architecture
- [docs/ADDING_TERMINALS.md](docs/ADDING_TERMINALS.md) - How to add new terminal parsers
- [docs/LESSONS_LEARNED.md](docs/LESSONS_LEARNED.md) - Technical deep dive

## Technical Details

### Backend
- FastAPI with native WebSockets
- Pexpect for PTY control
- Watermark flow control (pause at 100KB, resume at 10KB)
- Message batching (30ms window)
- Single-user mode (auto-closes old connections)
- Session persistence with UUID-based IDs
- Clipboard monitoring with change detection (pbcopy/pbpaste)

### Frontend
- Xterm.js 5.3+
- DOM renderer on mobile (better ANSI support)
- Canvas renderer on desktop (better performance)
- Exponential backoff reconnection (1s→30s with jitter)
- Auto-reconnects to existing sessions

### Security
- Token bucket rate limiting (10 msg/sec, 100KB/sec)
- Input size limits (10KB per message)
- Terminal size validation (1-500 rows/cols)
- CSP, X-Frame-Options, X-XSS-Protection headers
- Constant-time auth token comparison
- Log redaction for IPs, tokens, emails

### Terminal Parsers
- Ghostty: Key-value config parsing
- iTerm2: Binary plist with RGB float conversion
- Alacritty: YAML config with multi-file support
- Kitty: Key-value with include directives
- Terminal.app: NSColor/NSFont heuristic parsing

## Contributing

PRs welcome! Especially for:
- New terminal parsers (see `docs/ADDING_TERMINALS.md`)
- Bug fixes
- Documentation improvements
- Performance optimizations

Please read [SECURITY.md](SECURITY.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) before contributing.

## License

MIT License - see [LICENSE](LICENSE) file

## Philosophy

Built for developers who want Claude in their pocket without compromising on security or control. Read more about the [project philosophy](docs/REMOTE_ACCESS.md#for-contributors-why-we-dont-build-this) and why we recommend SSH + Tailscale for remote access instead of exposing WebSocket servers to the internet.

---

Found a bug or have a question?
**Open an issue:** https://github.com/MatthewJamisonJS/claude-on-the-go/issues

Security concern?
**Report privately:** https://github.com/MatthewJamisonJS/claude-on-the-go/security/advisories/new

Want to add a terminal parser?
**Check out:** [docs/ADDING_TERMINALS.md](docs/ADDING_TERMINALS.md)
