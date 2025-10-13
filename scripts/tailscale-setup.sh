#!/bin/bash

# tailscale-setup.sh
# Automated setup for remote access via SSH + Tailscale

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Helper functions
print_header() {
    echo -e "\n${BLUE}═══════════════════════════════════════════════════════════${NC}"
    echo -e "${BLUE}  $1${NC}"
    echo -e "${BLUE}═══════════════════════════════════════════════════════════${NC}\n"
}

print_success() {
    echo -e "${GREEN}✓${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}⚠${NC} $1"
}

print_error() {
    echo -e "${RED}✗${NC} $1"
}

print_info() {
    echo -e "${BLUE}ℹ${NC} $1"
}

# Check if running on macOS or Linux
if [[ "$OSTYPE" == "darwin"* ]]; then
    OS="macos"
elif [[ "$OSTYPE" == "linux-gnu"* ]]; then
    OS="linux"
else
    print_error "Unsupported operating system: $OSTYPE"
    print_info "This script supports macOS and Linux only."
    exit 1
fi

print_header "claude-on-the-go Remote Access Setup"

echo "This script will set up remote access to your Mac/Linux machine using SSH + Tailscale."
echo "It will:"
echo "  1. Install Tailscale (if not already installed)"
echo "  2. Enable SSH server"
echo "  3. Start Tailscale and get your connection details"
echo ""
read -p "Continue? (y/n) " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "Setup cancelled."
    exit 0
fi

# Step 1: Check and install Tailscale
print_header "Step 1: Installing Tailscale"

if command -v tailscale &> /dev/null; then
    print_success "Tailscale is already installed"
    TAILSCALE_VERSION=$(tailscale version | head -n 1)
    print_info "Version: $TAILSCALE_VERSION"
else
    print_info "Installing Tailscale..."

    if [[ "$OS" == "macos" ]]; then
        if ! command -v brew &> /dev/null; then
            print_error "Homebrew is required but not installed."
            print_info "Install Homebrew first: https://brew.sh"
            exit 1
        fi
        brew install tailscale
    elif [[ "$OS" == "linux" ]]; then
        curl -fsSL https://tailscale.com/install.sh | sh
    fi

    print_success "Tailscale installed successfully"
fi

# Step 2: Enable SSH
print_header "Step 2: Enabling SSH Server"

if [[ "$OS" == "macos" ]]; then
    SSH_STATUS=$(sudo systemsetup -getremotelogin 2>/dev/null | grep -o "On\|Off")

    if [[ "$SSH_STATUS" == "On" ]]; then
        print_success "SSH (Remote Login) is already enabled"
    else
        print_info "Enabling SSH (Remote Login)..."
        sudo systemsetup -setremotelogin on > /dev/null
        print_success "SSH enabled successfully"
    fi

elif [[ "$OS" == "linux" ]]; then
    if systemctl is-active --quiet ssh || systemctl is-active --quiet sshd; then
        print_success "SSH server is already running"
    else
        print_info "Starting SSH server..."
        if systemctl list-unit-files | grep -q "^ssh.service"; then
            sudo systemctl start ssh
            sudo systemctl enable ssh
        elif systemctl list-unit-files | grep -q "^sshd.service"; then
            sudo systemctl start sshd
            sudo systemctl enable sshd
        else
            print_error "SSH server not found. Please install openssh-server:"
            print_info "  Debian/Ubuntu: sudo apt install openssh-server"
            print_info "  Fedora/RHEL: sudo dnf install openssh-server"
            exit 1
        fi
        print_success "SSH server started and enabled"
    fi
fi

# Verify SSH is listening
if lsof -i :22 &> /dev/null || ss -ln | grep -q ":22"; then
    print_success "SSH server is listening on port 22"
else
    print_warning "SSH server might not be running properly"
    print_info "Try manually: sudo systemctl status ssh"
fi

# Step 3: Start Tailscale
print_header "Step 3: Starting Tailscale"

# First, ensure the Tailscale daemon is running
if [[ "$OS" == "macos" ]]; then
    DAEMON_STATUS=$(brew services list | grep tailscale | awk '{print $2}')

    if [[ "$DAEMON_STATUS" == "error" ]]; then
        print_warning "Tailscale daemon is in error state, restarting..."
        brew services restart tailscale
        sleep 3
    elif [[ "$DAEMON_STATUS" != "started" ]]; then
        print_info "Starting Tailscale daemon..."
        brew services start tailscale
        sleep 3
    else
        print_success "Tailscale daemon is already running"
    fi

    # Verify daemon is now running
    DAEMON_STATUS=$(brew services list | grep tailscale | awk '{print $2}')
    if [[ "$DAEMON_STATUS" == "started" ]]; then
        print_success "Tailscale daemon is running"
    else
        print_error "Failed to start Tailscale daemon (status: $DAEMON_STATUS)"
        print_info "Try manually: brew services restart tailscale"
        exit 1
    fi
elif [[ "$OS" == "linux" ]]; then
    if ! systemctl is-active --quiet tailscaled; then
        print_info "Starting Tailscale daemon..."
        sudo systemctl start tailscaled
        sudo systemctl enable tailscaled
        sleep 2
        print_success "Tailscale daemon started"
    else
        print_success "Tailscale daemon is already running"
    fi
fi

# Now check Tailscale connection status
TAILSCALE_STATUS=$(tailscale status 2>&1 || true)

if echo "$TAILSCALE_STATUS" | grep -q "Logged out\|not running"; then
    print_info "Connecting to Tailscale network..."
    print_info "A browser window will open for authentication."
    print_info "Please login using Google, GitHub, or Microsoft account."
    echo ""

    sudo tailscale up

    # Wait for Tailscale to be ready
    sleep 2

    print_success "Tailscale connected successfully"
elif echo "$TAILSCALE_STATUS" | grep -qE "100\.|fd7a:"; then
    print_success "Tailscale is already connected"
else
    print_warning "Tailscale status unclear, attempting to connect..."
    sudo tailscale up
    sleep 2
fi

# Get Tailscale information
print_header "Step 4: Connection Details"

TAILSCALE_IP=$(tailscale ip -4 2>&1 || echo "Unable to get IP")
TAILSCALE_HOSTNAME=$(hostname | tr '[:upper:]' '[:lower:]')
CURRENT_USER=$(whoami)

if [[ "$TAILSCALE_IP" == "Unable to get IP" ]] || [[ "$TAILSCALE_IP" == *"Failed"* ]] || [[ "$TAILSCALE_IP" == *"not running"* ]]; then
    print_error "Failed to get Tailscale IP address"
    echo ""
    print_info "Troubleshooting steps:"
    echo ""
    if [[ "$OS" == "macos" ]]; then
        echo "  1. Check daemon: ${BLUE}brew services list | grep tailscale${NC}"
        echo "  2. Start daemon: ${BLUE}brew services start tailscale${NC}"
        echo "  3. Check status: ${BLUE}tailscale status${NC}"
        echo "  4. Get IP: ${BLUE}tailscale ip -4${NC}"
    else
        echo "  1. Check daemon: ${BLUE}sudo systemctl status tailscaled${NC}"
        echo "  2. Start daemon: ${BLUE}sudo systemctl start tailscaled${NC}"
        echo "  3. Check status: ${BLUE}tailscale status${NC}"
        echo "  4. Get IP: ${BLUE}tailscale ip -4${NC}"
    fi
    echo ""
    print_info "If the daemon is running but you still can't get an IP:"
    echo "  - Try authenticating: ${BLUE}sudo tailscale up${NC}"
    echo "  - Check your Tailscale account: ${BLUE}https://login.tailscale.com/admin${NC}"
    echo ""
    exit 1
fi

print_success "Setup complete!"
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "📱 ${GREEN}On your iPhone/Android:${NC}"
echo ""
echo "  1. Install Tailscale app"
echo "     • iOS: https://apps.apple.com/app/tailscale/id1470499037"
echo "     • Android: https://play.google.com/store/apps/details?id=com.tailscale.ipn"
echo ""
echo "  2. Login with the ${YELLOW}SAME ACCOUNT${NC} you just used"
echo ""
echo "  3. Install a terminal app:"
echo "     • Blink Shell (iOS, paid, excellent): https://blink.sh"
echo "     • Termius (iOS/Android, freemium): https://termius.com"
echo "     • iSH (iOS, free): https://ish.app"
echo "     • Termux (Android, free): https://termux.com"
echo ""
echo "  4. Connect via SSH:"
echo ""
echo "     ${GREEN}ssh ${CURRENT_USER}@${TAILSCALE_IP}${NC}"
echo ""
echo "     Or using hostname (if MagicDNS enabled):"
echo "     ${GREEN}ssh ${CURRENT_USER}@${TAILSCALE_HOSTNAME}${NC}"
echo ""
echo "  5. Run claude commands:"
echo ""
echo "     ${BLUE}claude \"help me refactor this code\"${NC}"
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "💡 ${YELLOW}Pro Tips:${NC}"
echo ""
echo "  • Set up SSH keys to skip password:"
echo "    ${BLUE}ssh-keygen -t ed25519${NC}"
echo "    ${BLUE}ssh-copy-id ${CURRENT_USER}@${TAILSCALE_IP}${NC}"
echo ""
echo "  • Enable MagicDNS in Tailscale admin console for easier hostnames"
echo ""
echo "  • For unstable networks (trains/planes), install mosh:"
echo "    ${BLUE}brew install mosh${NC}"
echo "    Then connect with: ${BLUE}mosh ${CURRENT_USER}@${TAILSCALE_IP}${NC}"
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "📚 Need help? Check out: ${BLUE}docs/REMOTE_ACCESS.md${NC}"
echo ""
echo "❓ Issues? Open a ticket: ${BLUE}https://github.com/MatthewJamisonJS/claude-on-the-go/issues${NC}"
echo ""

# Save connection info to file
CONFIG_FILE="$HOME/.claude-on-the-go-remote"
cat > "$CONFIG_FILE" << EOF
# claude-on-the-go Remote Access Configuration
# Generated: $(date)

TAILSCALE_IP=$TAILSCALE_IP
TAILSCALE_HOSTNAME=$TAILSCALE_HOSTNAME
USERNAME=$CURRENT_USER

# Quick connect command:
# ssh $CURRENT_USER@$TAILSCALE_IP
EOF

print_success "Connection details saved to: $CONFIG_FILE"
echo ""

# Offer to test connection
echo ""
read -p "Would you like to test the SSH connection now? (y/n) " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    print_info "Testing SSH connection to localhost..."
    if ssh -o ConnectTimeout=5 -o StrictHostKeyChecking=no "$CURRENT_USER@localhost" "echo 'SSH connection successful!'" 2>/dev/null; then
        print_success "SSH is working correctly!"
        print_info "You can now connect from your phone using the command above."
    else
        print_warning "SSH test failed. This might be normal if you haven't set up SSH keys yet."
        print_info "Try connecting from your phone - you'll be prompted for your Mac password."
    fi
fi

echo ""
print_success "All done! Happy coding from your couch! 🛋️"
echo ""
