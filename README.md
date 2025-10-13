# claude-on-the-go

[![CI](https://github.com/MatthewJamisonJS/claude-on-the-go/actions/workflows/ci.yml/badge.svg)](https://github.com/MatthewJamisonJS/claude-on-the-go/actions/workflows/ci.yml)
[![Security](https://img.shields.io/badge/security-actively%20maintained-brightgreen)]()
[![License](https://img.shields.io/badge/license-MIT-blue.svg)]()

> Control your Mac's `claude` CLI from your phone. Because sometimes you just want to code from the couch.

Use Claude on your iPhone, Android, or any device with a browser - while your Mac does the heavy lifting. No cloud sync, no data leaks, just your local network keeping things fast and private.

## Table of Contents

- [Quick Start](#quick-start)
  - [Local WiFi (Same Network)](#local-wifi-same-network)
  - [Remote Access (Anywhere)](#remote-access-anywhere)
- [What's New in v1.3](#whats-new-in-v13)
- [Requirements](#requirements)
- [Features](#features)
- [Configuration](#configuration)
- [Troubleshooting](#troubleshooting)
- [Documentation](#documentation)
- [Contributing](#contributing)
- [License](#license)

## Quick Start

### Local WiFi (Same Network)

```bash
git clone https://github.com/MatthewJamisonJS/claude-on-the-go.git
cd claude-on-the-go
./install.sh
./start.sh
```

📲 Scan the QR code with your phone → instant access!

### Remote Access (Anywhere)

```bash
# Step 1: Download and install Tailscale
# macOS: https://tailscale.com/download/mac
# Linux: https://tailscale.com/download/linux

# Step 2: Run setup script
./scripts/tailscale-setup.sh

# Step 3: Configure for remote browser UI (optional)
cd claude-on-the-go
echo "HOST=0.0.0.0" >> .env
echo "ALLOWED_ORIGINS=http://$(tailscale ip -4):8001,http://localhost:8001" >> .env

# Step 4: From your phone's terminal app (Blink Shell, Termius, iSH)
ssh your-username@100.101.102.103
claude "help me refactor this code"
```

📖 **Detailed guide:** [Remote Access Setup](docs/REMOTE_ACCESS.md)

## What's New in v1.3

**Remote Access Option:** Connect from anywhere using SSH + Tailscale - no port forwarding or cloud services needed. Download Tailscale from the [official website](https://tailscale.com/download), then run `./scripts/tailscale-setup.sh` for automated configuration.

**Comparison:**
- **WebSocket** (local): 5-15ms latency, browser-based, same WiFi only
- **SSH + Tailscale** (remote): 20-50ms latency, works anywhere, survives network roaming

Use local WiFi (WebSocket) when you're home for fastest latency. Use SSH + Tailscale when you're away for anywhere-access.

## Requirements

**Mac/Linux:**
- Python 3.9+
- [Claude Code CLI](https://claude.ai/download) installed
- Same WiFi network for Mac and phone (local access only)

**Mobile Device:**
- Any modern browser (Safari, Chrome, Firefox) for local access
- OR terminal app ([Blink Shell](https://blink.sh/), [Termius](https://termius.com/), [iSH](https://ish.app/)) for remote access

## Features

- ✅ **Security**: Rate limiting, auth tokens, input validation, CSP headers
- ✅ **Session Persistence**: Reconnect seamlessly, sessions survive disconnections
- ✅ **Clipboard Sync**: Bidirectional sync between Mac and phone
- ✅ **Terminal Themes**: Auto-detects Ghostty, iTerm2, Alacritty, Kitty, Terminal.app
- ✅ **Mobile Optimized**: iOS safe areas, responsive sizing, keyboard-aware
- ✅ **Remote Access**: SSH + Tailscale for anywhere connectivity
- ✅ **Production Ready**: 60-min stability testing, memory leak detection

📖 **Detailed features:** [FEATURES.md](FEATURES.md)

## Configuration

Edit `.env` to customize (all optional):

```bash
# Network (for remote browser UI access)
HOST=0.0.0.0                    # Bind to all interfaces (local=localhost)
BACKEND_PORT=8000               # Backend WebSocket port
FRONTEND_PORT=8001              # Frontend HTTP port
ALLOWED_ORIGINS=http://100.101.102.103:8001  # Tailscale IP for remote access

# Security
ENABLE_AUTH=false               # Require token authentication
AUTH_TOKEN=your-secret-token    # Set your auth token

# Features
ENABLE_CLIPBOARD_SYNC=true      # Enable clipboard synchronization
CLIPBOARD_SYNC_INTERVAL=1.0     # Clipboard check interval (seconds)

# Logging
LOG_LEVEL=INFO                  # DEBUG, INFO, WARNING, ERROR
LOG_REDACTION=true              # Redact IPs/tokens from logs
```

## Troubleshooting

### Claude CLI Not Found
📥 Install from [https://claude.ai/download](https://claude.ai/download)

### Can't Connect from Phone (Local WiFi)
- Ensure you're on the same WiFi network
- Try the direct IP URL instead of `.local`
- Check Mac firewall settings (allow Python)

### Browser UI Not Loading (Remote Access)
```bash
# Check configuration
cat .env | grep -E "HOST|ALLOWED_ORIGINS"

# Should show:
# HOST=0.0.0.0
# ALLOWED_ORIGINS=http://100.101.102.103:8001,...

# If missing, add them:
echo "HOST=0.0.0.0" >> .env
echo "ALLOWED_ORIGINS=http://$(tailscale ip -4):8001,http://localhost:8001" >> .env
./stop.sh && ./start.sh
```

📖 **More troubleshooting:** [Remote Access Guide](docs/REMOTE_ACCESS.md#troubleshooting)

## Documentation

- **[Remote Access Guide](docs/REMOTE_ACCESS.md)** - SSH + Tailscale setup and usage
- **[Features](FEATURES.md)** - Comprehensive feature documentation
- **[Security Policy](docs/SECURITY.md)** - Security best practices
- **[Architecture](ARCHITECTURE.md)** - Technical architecture details
- **[Adding Terminals](docs/ADDING_TERMINALS.md)** - How to add terminal parser support

## Contributing

Contributions welcome! Especially:
- New terminal parsers (see `docs/ADDING_TERMINALS.md`)
- Bug fixes and documentation improvements
- Performance optimizations

Please read [SECURITY.md](SECURITY.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) before contributing.

## License

MIT License - see [LICENSE](LICENSE) file

Built for developers who want Claude in their pocket without compromising on security or control.

---

**Questions?** [Open an issue](https://github.com/MatthewJamisonJS/claude-on-the-go/issues)

**Security concern?** [Report privately](https://github.com/MatthewJamisonJS/claude-on-the-go/security/advisories/new)
