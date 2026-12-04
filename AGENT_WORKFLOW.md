# Pi Smart TV Workspace Rules
- Target device: Raspberry Pi 3B (armv7l, Debian Trixie, wired Ethernet 192.168.220.14, SSH alias pitv).
- Do NOT use Remote-SSH (32-bit rmv7l is unsupported). Edit files locally in this folder, then run .\deploy.ps1 in the terminal to push updates to pitv:~/tv-dashboard/ and restart start_tv.sh.
- Video/audio rules: Keep mpv at o=x11, sws-scaler=fast-bilinear, osc=yes, ytdl-format capped at height<=480 H.264 (codec^=avc1) with /usr/local/bin/yt-dlp and --js-runtimes=node:/usr/bin/nodejs, and pure ALSA HDMI audio (hdmi:CARD=vc4hdmi,DEV=0).
