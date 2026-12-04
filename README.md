# Pi Smart TV — True Black Android TV Dashboard for Raspberry Pi

A lightweight, low-overhead **Android TV-inspired Smart TV interface** built in Python (`tkinter` + `mpv` + `Flask`) specifically tuned for older/constrained boards like the **Raspberry Pi 3B** (1 GB RAM, ARMv7l, Debian Trixie / Raspberry Pi OS).

Instead of running a heavy Electron or browser shell, the entire launcher runs natively in pure `#000000` True Black Tkinter (~35 MB RAM, near-zero idle CPU) while delegating video playback to hardware-accelerated/tuned `mpv` and providing a mobile **Phone Remote & File Transfer Portal** on port `5000`.

---

## Features

- **True Black Android TV Home (`native_tv.py`)**:
  - Pure `#000000` OLED-friendly background with obsidian cards (`#0c0e14`) and high-contrast focus borders (`#ffffff`).
  - **Featured Spotlight Hero** showing the latest phone-transferred video with 1-click **Play Latest**, **Watch YouTube**, and an embedded scannable **QR Remote** card.
  - **D-Pad / Keyboard Arrow Navigation** (`Left` / `Right` / `Up` / `Down` + `Enter`) alongside mouse and phone touchpad support.
  - Live clock, HDMI volume badge, remote URL pill, and Reboot / Power Off / Exit controls.
- **Fast YouTube Client (`youtube_view.py`)**:
  - Sub-2-second search powered by direct YouTube `ytInitialData` HTML parsing with automatic `yt_dlp` Python API and CLI fallbacks.
  - Category chips (`Trending`, `Music`, `Malayalam`, `Tech`, `Gaming`, `Trailers`), 3-column thumbnail grid, and on-screen `matchbox-keyboard` trigger.
  - Background stream pre-warming (`edl://` split video+audio) capped at `480p` H.264 (`vcodec^=avc1`) for smooth playback without waiting on `mpv`'s `ytdl_hook`.
- **Floating TV OSD & Player Controls (`osd_bar.py`, `player_menu.py`, `audio_ctrl.py`)**:
  - Auto-hiding top bar (`54px`) that wakes on pointer movement with **← Back**, **☰ Menu**, **⏪ -10s**, **⏯ Play/Pause**, **⏩ +10s**, **🔇 Mute**, and **Vol - / Vol +**.
  - `PlayerMenu` popup for playback speed (`1.0x`–`2.0x`), audio track cycling, subtitle cycling, and aspect ratio overrides via `mpv`'s JSON IPC socket (`/tmp/mpvsocket`).
  - Pure ALSA HDMI audio control (`hdmi:CARD=vc4hdmi,DEV=0` + `amixer Master`).
- **Phone Remote & File Transfer Portal (`cast_server.py`)**:
  - Mobile web app served on `http://<pi-ip>:5000` (`Flask` threaded server).
  - Swipe touchpad + tap-to-click (`xdotool`), Back/Esc, Play/Pause, Volume/Mute, URL casting, and remote text typing.
  - **Chunked File Upload (`~/Videos/Phone_Transfers`)** with a live progress bar (`%` and `MB` readout), atomic `.part` file writes, Saved-on-TV file list with remote `▶ Play`, and instant auto-refresh on the TV screen upon upload completion.

---

## Project Structure

```text
tv-dashboard/
├── native_tv.py              # True-black Android TV home, D-pad nav, file browser & app launchers
├── youtube_view.py           # Fast YouTube search, thumbnail grid & pre-warmed mpv launcher
├── osd_bar.py                # Top auto-hiding floating OSD (Back, Menu, Seek, Play/Pause, Volume)
├── player_menu.py            # Modal player adjustment overlay via mpv JSON IPC
├── audio_ctrl.py             # ALSA Master volume control & /tmp/mpvsocket IPC helpers
├── cast_server.py            # Flask phone remote, touchpad, URL cast & chunked upload portal
├── start_tv.sh               # X11 launcher (sets US keymap, clears stale procs, starts cast + UI)
├── deploy.ps1                # Windows PowerShell deploy script (scp + py_compile + reload on pitv)
├── install.sh                # Automated Raspberry Pi OS setup script
├── requirements.txt          # Python package list
├── config/
│   ├── mpv.conf              # Tuned OpenGL fast-profile + ALSA HDMI + buffering settings
│   ├── input.conf            # Keyboard/remote shortcuts inside mpv
│   └── openbox-autostart     # Disables DPMS/screen blanking & launches start_tv.sh on login
└── AGENT_WORKFLOW.md         # Local development & deployment notes
```

---

## Requirements & Hardware Notes

Tested on **Raspberry Pi 3 Model B** (`armv7l`, 1 GB / 868 MB usable RAM) running **Raspberry Pi OS / Debian Trixie** with X11 + Openbox.

### Important Pi 3B Performance Notes
1. **Power Supply Matters (`throttled=0x50005` vs `0x50000`)**:
   - Under-voltage immediately locks the Pi 3B ARM clock down to **600 MHz** (half of `1.2 GHz`), causing heavy frame drops even at 480p.
   - Use a reliable **5V / 2.5A+** power supply and short, thick USB cable. Check with:
     ```bash
     vcgencmd get_throttled
     vcgencmd measure_clock arm
     ```
2. **`vo=gpu` (`gpu-api=opengl`, `profile=fast`) vs `vo=x11`**:
   - Software scaling to `1920x1080` via `vo=x11` saturates the Pi 3B CPU. Using `vo=gpu` with `gpu-api=opengl`, `profile=fast`, and `bilinear` scaling offloads YUV→RGB and scaling to VideoCore IV (`dtoverlay=vc4-kms-v3d`).
3. **Local 1080p Video Codecs (`H.264` vs `HEVC/H.265`)**:
   - Pi 3B has a **hardware decoder for H.264 (`h264_v4l2m2m` via `/dev/video10`)**, enabled in local playback with `--hwdec=auto-copy`.
   - Pi 3B has **no hardware HEVC (H.265) decoder**. 1080p HEVC files run in software on CPU (mitigated with `--vd-lavc-skiploopfilter=all`, though **H.264 (`x264`)** files are strongly recommended for smooth 1080p playback).
4. **Widevine DRM & Streaming Apps (JioHotstar)**:
   - `mpv` and `yt-dlp` cannot play Widevine DRM streams directly.
   - Legacy third-party Hotstar Kodi add-ons broke following the JioCinema + Disney+ Hotstar (JioHotstar) merge.
   - For DRM sites, either **cast/mirror from a phone/laptop**, or install `firefox-esr` / `chromium` (note that desktop browsers are heavy on 868 MB RAM). `install.sh` automatically registers `/opt/WidevineCdm` for Chromium if `libwidevinecdm0` is installed.

---

## Installation (on Raspberry Pi)

1. **Ensure KMS graphics & HDMI audio** are enabled in `/boot/firmware/config.txt`:
   ```ini
   dtoverlay=vc4-kms-v3d
   hdmi_drive=2
   gpu_mem=128
   ```
   *(Reboot if you change `/boot/firmware/config.txt`.)*

2. **Clone the repository and run the installer**:
   ```bash
   git clone https://github.com/adithyankoonoth/Raspberry-Pi---Smart-TV.git ~/tv-dashboard
   cd ~/tv-dashboard
   chmod +x install.sh
   ./install.sh
   ```

3. **Launch manually (or reboot into Openbox autostart)**:
   ```bash
   DISPLAY=:0 ~/tv-dashboard/start_tv.sh
   ```

---

## Remote Deployment Workflow (Windows → Pi)

Because 32-bit `armv7l` is unsupported by VS Code Remote-SSH, edit files locally on Windows and deploy over SSH using your `pitv` SSH alias (`~/.ssh/config`):

```powershell
.\deploy.ps1
```

`deploy.ps1` copies all `.py` and `.sh` files to `pitv:~/tv-dashboard/`, normalizes shell line endings, runs `python3 -m py_compile`, and restarts `start_tv.sh` cleanly via `setsid -f`.

---

## Using the Phone Remote & File Transfer Portal

1. Scan the **QR code** on the TV home screen (or open `http://<pi-ip>:5000` in your phone browser on the same network).
2. **Touchpad**: Swipe to move the TV cursor, tap to click.
3. **Cast / Text**: Paste a video URL and tap **Play on TV**, or send text to focused inputs (such as the YouTube search bar).
4. **Upload Videos**: Choose an `.mp4` or `.mkv` file and tap **Upload to TV**. A live progress bar tracks the upload, and the TV's **File Transfers** screen refreshes automatically as soon as the upload finishes.

---

## Troubleshooting

- **Keyboard types Hindi / wrong symbols**:
  `start_tv.sh` forces `setxkbmap -layout us` on startup. To change the system-wide default permanently, run `sudo localectl set-x11-keymap us`.
- **Check runtime logs on the Pi**:
  - UI & `mpv` output: `/tmp/tv_ui.log`
  - Phone remote Flask server: `/tmp/cast_server.log`
  - YouTube search diagnostics: `/tmp/yt_search.log`
- **No HDMI audio**:
  Verify `aplay -l` lists `vc4hdmi` and test `mpv --ao=alsa --audio-device=alsa/hdmi:CARD=vc4hdmi,DEV=0 <file>`.
