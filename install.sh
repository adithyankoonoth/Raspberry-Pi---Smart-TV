#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "[1/6] Installing Raspberry Pi OS system packages..."
sudo apt-get update
sudo apt-get install -y \
  mpv \
  ffmpeg \
  alsa-utils \
  python3-tk \
  python3-pil \
  python3-pil.imagetk \
  python3-flask \
  python3-pip \
  matchbox-keyboard \
  xdotool \
  unclutter \
  openbox \
  x11-xserver-utils \
  nodejs

# Widevine CDM (optional, needed for DRM-capable browsers)
sudo apt-get install -y libwidevinecdm0 || true

echo "[2/6] Installing Python packages (yt-dlp, qrcode)..."
python3 -m pip install --user --break-system-packages --upgrade yt-dlp qrcode

# Ensure /usr/local/bin/yt-dlp points to the pip-installed yt-dlp binary
if [ -x "$HOME/.local/bin/yt-dlp" ]; then
  sudo ln -sf "$HOME/.local/bin/yt-dlp" /usr/local/bin/yt-dlp
fi
if [ -x /usr/bin/nodejs ] && [ ! -e /usr/local/bin/node ]; then
  sudo ln -sf /usr/bin/nodejs /usr/local/bin/node
fi

echo "[3/6] Installing mpv & Openbox configuration..."
mkdir -p "$HOME/.config/mpv" "$HOME/.config/openbox" "$HOME/Videos/Phone_Transfers"
cp "$REPO_DIR/config/mpv.conf" "$HOME/.config/mpv/mpv.conf"
cp "$REPO_DIR/config/input.conf" "$HOME/.config/mpv/input.conf"

if [ ! -f "$HOME/.config/openbox/autostart" ]; then
  sed "s|/home/adithyan/tv-dashboard|$REPO_DIR|g" "$REPO_DIR/config/openbox-autostart" > "$HOME/.config/openbox/autostart"
  chmod +x "$HOME/.config/openbox/autostart"
fi

echo "[4/6] Registering Widevine CDM path (if /opt/WidevineCdm exists)..."
if [ -d /opt/WidevineCdm ]; then
  mkdir -p "$HOME/.config/chromium/WidevineCdm"
  printf '{"Path":"/opt/WidevineCdm"}\n' > "$HOME/.config/chromium/WidevineCdm/latest-component-updated-widevine-cdm"
fi

echo "[5/6] Setting US English keyboard layout..."
if command -v localectl >/dev/null 2>&1; then
  sudo localectl set-x11-keymap us || true
fi
if [ -n "${DISPLAY:-}" ]; then
  setxkbmap -layout us || true
fi

echo "[6/6] Finalizing scripts..."
chmod +x "$REPO_DIR/start_tv.sh" "$REPO_DIR/install.sh"

echo "Installation complete! Start the TV dashboard with:"
echo "  DISPLAY=:0 $REPO_DIR/start_tv.sh"
