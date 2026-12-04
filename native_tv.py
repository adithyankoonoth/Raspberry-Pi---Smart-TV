import json, os, shutil, socket, subprocess, threading, time
import tkinter as tk
from pathlib import Path
import qrcode
from PIL import Image, ImageTk
from audio_ctrl import get_volume, send_mpv_cmd
from osd_bar import FloatingOSD
from youtube_view import YouTubeView

class PiSmartTV(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Pi Smart TV")
        self.configure(bg="#000000")
        self.attributes("-fullscreen", True)
        self.geometry("1920x1080+0+0")
        self.active_proc = None
        self.qr_img_ref = None
        self.qr_mini_ref = None
        self.app_cards = []
        self.selected_idx = 0

        self.home_frame = tk.Frame(self, bg="#000000")
        self.sub_frame = tk.Frame(self, bg="#000000")

        self.osd = FloatingOSD(self, on_back_cb=self.return_home)
        self._build_home()
        self._bind_dpad()
        self.show_home()
        self._tick_clock()

    def _get_ip(self):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except Exception:
            return "adithyan.local"

    def _ensure_widevine_registered(self):
        """Register /opt/WidevineCdm with Chromium's component loader if present."""
        widevine_dir = Path("/opt/WidevineCdm")
        if not widevine_dir.is_dir():
            return
        reg_dir = Path.home() / ".config/chromium/WidevineCdm"
        reg_file = reg_dir / "latest-component-updated-widevine-cdm"
        try:
            reg_dir.mkdir(parents=True, exist_ok=True)
            desired = json.dumps({"Path": str(widevine_dir)}) + "\n"
            if not reg_file.exists() or reg_file.read_text(encoding="utf-8", errors="ignore").strip() != desired.strip():
                reg_file.write_text(desired, encoding="utf-8")
        except Exception:
            pass

    def _find_chromium(self):
        return shutil.which("chromium") or shutil.which("chromium-browser")

    def _chromium_cmd(self, url, app_mode=True, drm=False):
        chrome = self._find_chromium() or "chromium"
        cmd = [
            chrome,
            "--start-fullscreen",
            "--window-position=0,0",
            "--window-size=1920,1080",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-infobars",
            "--autoplay-policy=no-user-gesture-required",
            "--disable-dev-shm-usage",
            "--disable-gpu-sandbox",
            "--disable-features=Vulkan",
        ]
        if drm:
            cmd.extend([
                "--disable-gpu-compositing",
                "--enable-features=EncryptedMediaEncryptionSchemeQuery",
                "--no-pings",
            ])
        cmd.append(f"--app={url}" if app_mode else url)
        return cmd

    def _launch_chromium(self, url, app_mode=True, drm=False, status_lbl=None):
        if drm:
            self._ensure_widevine_registered()
        if not self._find_chromium():
            if status_lbl is not None and status_lbl.winfo_exists():
                status_lbl.configure(
                    text="Chromium is not installed on this Pi.\nRun on pitv: sudo apt update && sudo apt install -y chromium",
                    fg="#f87171",
                )
            return None
        self._stop_active_media()
        proc = subprocess.Popen(
            self._chromium_cmd(url, app_mode=app_mode, drm=drm),
            env={**os.environ, "DISPLAY": ":0"},
        )
        self.active_proc = proc
        return proc

    def _latest_transfer(self):
        folder = Path.home() / "Videos/Phone_Transfers"
        if not folder.is_dir():
            return None
        files = [f for f in folder.iterdir() if f.is_file() and not f.name.startswith(".")]
        if not files:
            return None
        return max(files, key=lambda f: f.stat().st_mtime)

    def _build_home(self):
        ip = self._get_ip()
        url = f"http://{ip}:5000"

        # Top Android TV Status Header
        header = tk.Frame(self.home_frame, bg="#000000", padx=56, pady=24)
        header.pack(fill="x")

        brand = tk.Frame(header, bg="#000000")
        brand.pack(side="left")
        badge = tk.Frame(brand, bg="#38bdf8", padx=9, pady=4)
        badge.pack(side="left", padx=(0, 12))
        tk.Label(badge, text="TV", font=("Sans", 13, "bold"), fg="#000000", bg="#38bdf8").pack()
        tk.Label(brand, text="Pi Smart TV", font=("Sans", 24, "bold"), fg="#ffffff", bg="#000000").pack(side="left")

        right_bar = tk.Frame(header, bg="#000000")
        right_bar.pack(side="right")

        self.clock_var = tk.StringVar(value=time.strftime("%I:%M %p"))
        tk.Label(right_bar, textvariable=self.clock_var, font=("Sans", 14, "bold"), fg="#e2e8f0", bg="#000000").pack(side="right", padx=(16, 0))

        self.vol_status_var = tk.StringVar(value=f"🔊 {get_volume()}%")
        tk.Label(right_bar, textvariable=self.vol_status_var, font=("Sans", 12, "bold"), fg="#38bdf8",
                 bg="#0d0f14", padx=14, pady=6).pack(side="right", padx=6)

        remote_pill = tk.Label(right_bar, text=f"📱 {url}", font=("Sans", 12, "bold"), fg="#e2e8f0",
                               bg="#0d0f14", padx=14, pady=6, cursor="hand2")
        remote_pill.pack(side="right", padx=6)
        remote_pill.bind("<Button-1>", lambda e: self.open_qr_popup())

        tk.Button(right_bar, text="⏻", command=lambda: subprocess.Popen(["sudo", "shutdown", "-h", "now"]),
                  font=("Sans", 13, "bold"), fg="#fca5a5", bg="#1f0a0a", activebackground="#991b1b",
                  relief="flat", bd=0, padx=14, pady=5, cursor="hand2").pack(side="right", padx=4)
        tk.Button(right_bar, text="↻", command=lambda: subprocess.Popen(["sudo", "reboot"]),
                  font=("Sans", 13, "bold"), fg="#fcd34d", bg="#1c1506", activebackground="#b45309",
                  relief="flat", bd=0, padx=14, pady=5, cursor="hand2").pack(side="right", padx=4)
        tk.Button(right_bar, text="✕", command=self.destroy,
                  font=("Sans", 13, "bold"), fg="#94a3b8", bg="#0d0f14", activebackground="#1e293b",
                  relief="flat", bd=0, padx=14, pady=5, cursor="hand2").pack(side="right", padx=4)

        # Android TV Hero Spotlight Card
        hero_wrap = tk.Frame(self.home_frame, bg="#000000", padx=56, pady=6)
        hero_wrap.pack(fill="x")

        hero = tk.Frame(hero_wrap, bg="#0a0c12", padx=36, pady=26,
                        highlightthickness=1, highlightbackground="#1c212e")
        hero.pack(fill="x")

        hero_left = tk.Frame(hero, bg="#0a0c12")
        hero_left.pack(side="left", fill="both", expand=True)

        tk.Label(hero_left, text="FEATURED  •  TRUE BLACK TV HOME", font=("Sans", 10, "bold"),
                 fg="#38bdf8", bg="#0a0c12").pack(anchor="w")
        tk.Label(hero_left, text="Stream YouTube, Cast or Watch Local Media", font=("Sans", 23, "bold"),
                 fg="#ffffff", bg="#0a0c12").pack(anchor="w", pady=(6, 6))

        self.hero_sub_var = tk.StringVar(value="480p YouTube • Phone Remote & File Transfers • HDMI Audio")
        tk.Label(hero_left, textvariable=self.hero_sub_var, font=("Sans", 12),
                 fg="#8b95a7", bg="#0a0c12").pack(anchor="w", pady=(0, 18))

        cta_row = tk.Frame(hero_left, bg="#0a0c12")
        cta_row.pack(anchor="w")

        tk.Button(cta_row, text="▶  Watch YouTube", command=self.open_youtube,
                  font=("Sans", 13, "bold"), fg="#000000", bg="#ffffff",
                  activebackground="#e2e8f0", activeforeground="#000000",
                  relief="flat", bd=0, padx=22, pady=10, cursor="hand2").pack(side="left", padx=(0, 12))

        tk.Button(cta_row, text="📁  File Transfers", command=self.open_files,
                  font=("Sans", 13, "bold"), fg="#f8fafc", bg="#161a24",
                  activebackground="#232938", activeforeground="#ffffff",
                  relief="flat", bd=0, padx=20, pady=10, cursor="hand2").pack(side="left", padx=(0, 12))

        self.play_latest_btn = tk.Button(
            cta_row, text="🎬  Play Latest Transfer", command=self._play_latest_transfer,
            font=("Sans", 13, "bold"), fg="#38bdf8", bg="#0f172a",
            activebackground="#1e293b", activeforeground="#ffffff",
            relief="flat", bd=0, padx=20, pady=10, cursor="hand2"
        )
        self.play_latest_btn.pack(side="left")

        # Mini QR Remote Tile on Hero Right
        hero_right = tk.Frame(hero, bg="#0f121a", padx=14, pady=12, cursor="hand2",
                              highlightthickness=1, highlightbackground="#232938")
        hero_right.pack(side="right", padx=(24, 0))
        qr_img = qrcode.make(url).resize((122, 122))
        self.qr_mini_ref = ImageTk.PhotoImage(qr_img)
        qr_lbl = tk.Label(hero_right, image=self.qr_mini_ref, bg="#ffffff", bd=3, cursor="hand2")
        qr_lbl.pack()
        qr_txt = tk.Label(hero_right, text="Scan Phone Remote", font=("Sans", 10, "bold"),
                          fg="#cbd5e1", bg="#0f121a", cursor="hand2")
        qr_txt.pack(pady=(8, 0))
        for w in (hero_right, qr_lbl, qr_txt):
            w.bind("<Button-1>", lambda e: self.open_qr_popup())

        # "Your Apps" Section Header
        apps_hdr = tk.Frame(self.home_frame, bg="#000000", padx=56)
        apps_hdr.pack(fill="x", pady=(18, 6))
        tk.Label(apps_hdr, text="Your Apps", font=("Sans", 16, "bold"), fg="#f8fafc", bg="#000000").pack(side="left")
        tk.Label(apps_hdr, text="Arrow Keys + Enter  •  Mouse / Phone Touchpad", font=("Sans", 11),
                 fg="#64748b", bg="#000000").pack(side="right")

        # 2x4 Android TV App Cards Grid
        grid = tk.Frame(self.home_frame, bg="#000000", padx=48, pady=4)
        grid.pack(fill="both", expand=True)

        tiles = [
            ("▶", "YouTube", "480p Fast Player & Search", "#dc2626", "STREAM", self.open_youtube),
            ("★", "JioHotstar", "Widevine / Screencast Guide", "#2563eb", "DRM", self.open_jiohotstar),
            ("📡", "Screencast", "Phone Cast & Web Mirror", "#0284c7", "MIRROR", self.open_screencast),
            ("📁", "File Transfer", "Auto-Refresh Phone Uploads", "#d97706", "UPLOAD", self.open_files),
            ("🎵", "Music Mix", "Lofi & Chill HDMI Audio", "#7c3aed", "AUDIO", self.open_music),
            ("🌐", "Browser", "Fullscreen Web Browser", "#1d4ed8", "WEB", self.open_browser),
            ("🎬", "Local Videos", "Play Saved MKV / MP4 Media", "#059669", "MEDIA", self.open_files),
            ("📱", "Phone Remote", "Touchpad, Keyboard & Upload", "#0d9488", "PAIR", self.open_qr_popup),
        ]

        self.app_cards = []
        for idx, (icon, title, sub, color, tag, cb) in enumerate(tiles):
            r, c = divmod(idx, 4)
            grid.grid_rowconfigure(r, weight=1)
            grid.grid_columnconfigure(c, weight=1)

            card = tk.Frame(grid, bg="#0c0e14", cursor="hand2", padx=20, pady=18,
                            highlightthickness=2, highlightbackground="#1c212e")
            card.grid(row=r, column=c, padx=10, pady=10, sticky="nsew")

            top_row = tk.Frame(card, bg="#0c0e14")
            top_row.pack(fill="x", pady=(0, 14))

            icon_badge = tk.Frame(top_row, bg=color, width=52, height=52)
            icon_badge.pack_propagate(False)
            icon_badge.pack(side="left")
            icon_lbl = tk.Label(icon_badge, text=icon, font=("Sans", 22, "bold"), fg="#ffffff", bg=color)
            icon_lbl.place(relx=0.5, rely=0.5, anchor="center")

            tag_lbl = tk.Label(top_row, text=tag, font=("Sans", 9, "bold"), fg="#8b95a7", bg="#141824", padx=8, pady=3)
            tag_lbl.pack(side="right", anchor="n")

            t_lbl = tk.Label(card, text=title, font=("Sans", 17, "bold"), fg="#ffffff", bg="#0c0e14", anchor="w")
            t_lbl.pack(fill="x")
            s_lbl = tk.Label(card, text=sub, font=("Sans", 11), fg="#8b95a7", bg="#0c0e14", anchor="w")
            s_lbl.pack(fill="x", pady=(4, 0))

            widgets = (card, top_row, icon_badge, icon_lbl, tag_lbl, t_lbl, s_lbl)
            self.app_cards.append({"card": card, "bg_widgets": (card, top_row, t_lbl, s_lbl), "cb": cb})

            for w in widgets:
                w.bind("<Button-1>", lambda e, fn=cb, i=idx: (self._select_card(i), fn()))
                w.bind("<Enter>", lambda e, i=idx: self._select_card(i))

        self._select_card(0)

    def _select_card(self, idx):
        if not self.app_cards:
            return
        self.selected_idx = idx % len(self.app_cards)
        for i, item in enumerate(self.app_cards):
            focused = (i == self.selected_idx)
            bg = "#141824" if focused else "#0c0e14"
            border = "#ffffff" if focused else "#1c212e"
            item["card"].configure(highlightbackground=border, bg=bg)
            for w in item["bg_widgets"]:
                w.configure(bg=bg)

    def _bind_dpad(self):
        def move(delta):
            if not self.home_frame.winfo_ismapped():
                return
            self._select_card((self.selected_idx + delta) % len(self.app_cards))

        def activate(event=None):
            if self.home_frame.winfo_ismapped() and self.app_cards:
                self.app_cards[self.selected_idx]["cb"]()

        self.bind("<Left>", lambda e: move(-1))
        self.bind("<Right>", lambda e: move(1))
        self.bind("<Up>", lambda e: move(-4))
        self.bind("<Down>", lambda e: move(4))
        self.bind("<Return>", activate)
        self.bind("<KP_Enter>", activate)

    def _tick_clock(self):
        try:
            self.clock_var.set(time.strftime("%I:%M %p"))
        except Exception:
            pass
        self.after(30000, self._tick_clock)

    def _refresh_home_status(self):
        try:
            self.vol_status_var.set(f"🔊 {get_volume()}%")
            latest = self._latest_transfer()
            if latest:
                mb = latest.stat().st_size / (1024 * 1024)
                self.hero_sub_var.set(f"Latest transfer: {latest.name[:44]} ({mb:.1f} MB)  •  HDMI Audio")
                self.play_latest_btn.configure(state="normal")
            else:
                self.hero_sub_var.set("480p YouTube  •  Phone Remote & File Transfers  •  HDMI Audio")
                self.play_latest_btn.configure(state="disabled")
        except Exception:
            pass

    def _play_latest_transfer(self):
        latest = self._latest_transfer()
        if not latest:
            self.open_files()
            return
        self.show_subpage()
        tk.Label(self.sub_frame, text=f"Playing: {latest.name}\nMove mouse or phone touchpad for Back, Seek & Volume controls.",
                 font=("Sans", 15), fg="#94a3b8", bg="#000000").pack(expand=True)
        self._launch_local_mpv(str(latest))

    def _launch_local_mpv(self, path_str):
        self._stop_active_media()
        if self.osd:
            self.osd.set_active(True)
        self.active_proc = subprocess.Popen(
            [
                "mpv", "--fs", "--osc=yes", "--hwdec=auto-copy",
                "--vd-lavc-skiploopfilter=all", "--no-ytdl", path_str,
            ],
            env={**os.environ, "DISPLAY": ":0"},
        )
        self.after(1600, lambda: self.osd and self.osd.wake())

    def show_home(self):
        for w in self.sub_frame.winfo_children():
            if hasattr(w, "cleanup"):
                w.cleanup()
            w.destroy()
        self.sub_frame.pack_forget()
        self.home_frame.pack(fill="both", expand=True)
        self._refresh_home_status()
        if self.osd:
            self.osd.set_active(False)

    def show_subpage(self):
        self.home_frame.pack_forget()
        for w in self.sub_frame.winfo_children():
            if hasattr(w, "cleanup"):
                w.cleanup()
            w.destroy()
        self.sub_frame.pack(fill="both", expand=True)
        if self.osd:
            self.osd.set_active(True)

    def _stop_active_media(self):
        send_mpv_cmd(["quit"])
        if self.active_proc and self.active_proc.poll() is None:
            self.active_proc.terminate()
            self.active_proc = None
        subprocess.run(["pkill", "-x", "mpv"], check=False)

    def return_home(self):
        self._stop_active_media()
        self.show_home()

    def open_youtube(self):
        self.show_subpage()
        yt = YouTubeView(self.sub_frame, self.osd, on_back_cb=self.return_home)
        yt.pack(fill="both", expand=True)

    def _ensure_kodi_widevine(self):
        widevine_so = Path("/opt/WidevineCdm/gmp-widevinecdm/latest/libwidevinecdm.so")
        manifest_src = Path("/opt/WidevineCdm/manifest.json")
        if not widevine_so.is_file():
            return
        cdm_dir = Path.home() / ".kodi/cdm"
        try:
            cdm_dir.mkdir(parents=True, exist_ok=True)
            so_dst = cdm_dir / "libwidevinecdm.so"
            if not so_dst.exists():
                so_dst.symlink_to(widevine_so)
            mf_dst = cdm_dir / "manifest.json"
            if manifest_src.is_file() and not mf_dst.exists():
                mf_dst.symlink_to(manifest_src)
        except Exception:
            pass

    def open_jiohotstar(self):
        self.show_subpage()
        kodi = shutil.which("kodi")
        if kodi:
            self._ensure_kodi_widevine()
            self._stop_active_media()
            tk.Label(self.sub_frame, text="Launching Kodi for JioHotstar (Widevine DRM)...\nUse Back or Esc to return home.",
                     font=("Sans", 16), fg="#94a3b8", bg="#000000").pack(expand=True)
            self.active_proc = subprocess.Popen([kodi, "--standalone", "-fs"], env={**os.environ, "DISPLAY": ":0"})
            return

        ff = shutil.which("firefox-esr") or shutil.which("firefox")
        if ff:
            self._stop_active_media()
            tk.Label(self.sub_frame, text="JioHotstar is launching in Firefox...\nMove mouse or phone touchpad to show Back & Volume controls.",
                     font=("Sans", 16), fg="#94a3b8", bg="#000000").pack(expand=True)
            self.active_proc = subprocess.Popen([ff, "--kiosk", "https://www.hotstar.com/in"], env={**os.environ, "DISPLAY": ":0"})
            return

        box = tk.Frame(self.sub_frame, bg="#0c0e14", padx=44, pady=34,
                       highlightthickness=1, highlightbackground="#1c212e")
        box.pack(expand=True)
        tk.Label(box, text="★ JioHotstar (Without Chromium)", font=("Sans", 22, "bold"), fg="#ffffff", bg="#0c0e14").pack(pady=(0, 12))
        tk.Label(
            box,
            text=(
                "JioHotstar streams require Widevine DRM, so mpv/yt-dlp cannot play them directly.\n"
                "Note: Legacy Hotstar Kodi add-ons broke after the JioHotstar merger.\n\n"
                "Best options on Pi 3B without Chromium:\n"
                "  1. Cast / mirror from your phone or laptop via Screencast below.\n"
                "  2. Or install Firefox ESR (supports /opt/WidevineCdm):\n"
                "     sudo apt update && sudo apt install -y firefox-esr"
            ),
            font=("Sans", 13), fg="#cbd5e1", bg="#0c0e14", justify="left",
        ).pack(pady=10)
        tk.Button(box, text="📡 Open Screencast / Phone Cast", command=self.open_screencast,
                  font=("Sans", 14, "bold"), fg="#000000", bg="#ffffff", relief="flat", padx=22, pady=10, cursor="hand2").pack(pady=10)

    def open_browser(self):
        self.show_subpage()
        lbl = tk.Label(self.sub_frame, text="Browser is running in fullscreen...", font=("Sans", 16), fg="#94a3b8", bg="#000000")
        lbl.pack(expand=True)
        self._launch_chromium("https://www.google.com", app_mode=False, drm=False, status_lbl=lbl)

    def open_screencast(self):
        self.show_subpage()
        ip = self._get_ip()
        box = tk.Frame(self.sub_frame, bg="#0c0e14", padx=44, pady=34,
                       highlightthickness=1, highlightbackground="#1c212e")
        box.pack(expand=True)
        tk.Label(box, text="📡 Wireless Screencast & Phone Cast", font=("Sans", 22, "bold"), fg="#ffffff", bg="#0c0e14").pack(pady=(0, 12))
        tk.Label(box, text=f"1. Open http://{ip}:5000 on your phone to cast any video link or upload files\n2. Or launch the fullscreen Web Mirror receiver below:",
                 font=("Sans", 14), fg="#cbd5e1", bg="#0c0e14", justify="left").pack(pady=10)
        cast_status = tk.Label(box, text="", font=("Sans", 13), fg="#94a3b8", bg="#0c0e14")
        cast_status.pack(pady=(4, 0))
        tk.Button(box, text="🌐 Start Fullscreen Web Cast Receiver",
                  command=lambda: self._launch_chromium("https://vdo.ninja/?view=pitvcast&solo", app_mode=True, drm=False, status_lbl=cast_status),
                  font=("Sans", 15, "bold"), fg="#000000", bg="#ffffff", relief="flat", padx=24, pady=12, cursor="hand2").pack(pady=12)

    def open_music(self):
        self.show_subpage()
        box = tk.Frame(self.sub_frame, bg="#0c0e14", padx=44, pady=34,
                       highlightthickness=1, highlightbackground="#1c212e")
        box.pack(expand=True)
        status = tk.StringVar(value="🎵 Loading Lofi & Chill Mix...")
        tk.Label(box, textvariable=status, font=("Sans", 20, "bold"), fg="#38bdf8", bg="#0c0e14").pack(pady=12)
        tk.Button(box, text="⏯ Play / Pause", command=lambda: send_mpv_cmd(["cycle", "pause"]),
                  font=("Sans", 14, "bold"), fg="#000000", bg="#ffffff", relief="flat", padx=22, pady=10, cursor="hand2").pack(pady=8)

        def start_mix():
            try:
                urls = subprocess.check_output(
                    ["/usr/local/bin/yt-dlp", "--js-runtimes", "node:/usr/bin/nodejs", "--no-warnings", "-f", "bestaudio/best", "-g", "ytsearch1:lofi hip hop radio beats to relax"],
                    text=True, stderr=subprocess.DEVNULL, timeout=20
                ).strip().splitlines()
                if urls:
                    self._stop_active_media()
                    self.active_proc = subprocess.Popen(["mpv", "--no-video", "--no-ytdl", urls[0]], env={**os.environ, "DISPLAY": ":0"})
                    self.after(0, lambda: status.set("🎶 Playing Lofi Chill Mix (HDMI Audio)"))
            except Exception as exc:
                self.after(0, lambda e=exc: status.set(f"Music error: {str(e)[:32]}"))

        threading.Thread(target=start_mix, daemon=True).start()

    def open_files(self):
        self.show_subpage()
        folder = Path.home() / "Videos/Phone_Transfers"
        folder.mkdir(parents=True, exist_ok=True)
        signal_file = Path("/tmp/pitv_last_upload")

        wrap = tk.Frame(self.sub_frame, bg="#000000", padx=48, pady=12)
        wrap.pack(fill="both", expand=True, pady=(60, 16))

        hdr = tk.Frame(wrap, bg="#000000")
        hdr.pack(fill="x", pady=(0, 12))
        tk.Label(hdr, text="📁 Phone Transfers (Newest First)", font=("Sans", 20, "bold"), fg="#ffffff", bg="#000000").pack(side="left")
        status_var = tk.StringVar(value="")
        tk.Label(hdr, textvariable=status_var, font=("Sans", 12, "bold"), fg="#38bdf8", bg="#000000").pack(side="left", padx=18)

        list_frame = tk.Frame(wrap, bg="#080a0f", padx=18, pady=14,
                              highlightthickness=1, highlightbackground="#1c212e")
        list_frame.pack(fill="both", expand=True)

        def folder_signature():
            files = []
            for f in folder.iterdir():
                if f.is_file() and not f.name.startswith("."):
                    st = f.stat()
                    files.append((f.name, st.st_size, st.st_mtime_ns, f))
            files.sort(key=lambda item: item[2], reverse=True)
            sig_files = tuple((name, sz, mt) for name, sz, mt, _ in files)
            sig_mtime = signal_file.stat().st_mtime_ns if signal_file.exists() else 0
            return (sig_files, sig_mtime), [f for _, _, _, f in files]

        last_sig = [None]

        def refresh_list(announce=False):
            if not list_frame.winfo_exists():
                return
            sig, files = folder_signature()
            last_sig[0] = sig
            for w in list_frame.winfo_children():
                w.destroy()
            if not files:
                status_var.set("")
                ip = self._get_ip()
                tk.Label(list_frame, text=f"No files transferred yet.\nScan QR Remote or open http://{ip}:5000 on your phone to send videos.",
                         font=("Sans", 15), fg="#94a3b8", bg="#080a0f", pady=48).pack()
                return
            if announce:
                status_var.set(f"New upload ready: {files[0].name}")
            else:
                status_var.set(f"{len(files)} file(s)")
            for f in files[:10]:
                row = tk.Frame(list_frame, bg="#0e1118", pady=10, padx=16,
                               highlightthickness=1, highlightbackground="#1c212e")
                row.pack(fill="x", pady=5)
                mb = f.stat().st_size / (1024 * 1024)
                tk.Label(row, text=f"{f.name}  ({mb:.1f} MB)", font=("Sans", 13, "bold"), fg="#f8fafc", bg="#0e1118", anchor="w").pack(side="left", fill="x", expand=True)
                tk.Button(row, text="▶ Play", command=lambda p_str=str(f): self._launch_local_mpv(p_str),
                          font=("Sans", 12, "bold"), fg="#000000", bg="#ffffff", relief="flat", padx=18, pady=6, cursor="hand2").pack(side="right", padx=6)
                tk.Button(row, text="🗑 Delete", command=lambda fp=f: (fp.unlink(missing_ok=True), refresh_list()),
                          font=("Sans", 12, "bold"), fg="#fff", bg="#dc2626", relief="flat", padx=14, pady=6, cursor="hand2").pack(side="right", padx=6)

        def watch_folder():
            if not list_frame.winfo_exists():
                return
            try:
                sig, _ = folder_signature()
                if sig != last_sig[0]:
                    refresh_list(announce=True)
            except Exception:
                pass
            list_frame.after(350, watch_folder)

        tk.Button(hdr, text="↻ Refresh", command=lambda: refresh_list(), font=("Sans", 12, "bold"),
                  fg="#fff", bg="#141720", relief="flat", padx=16, pady=6, cursor="hand2").pack(side="right")
        refresh_list()
        list_frame.after(350, watch_folder)

    def open_qr_popup(self):
        url = f"http://{self._get_ip()}:5000"
        popup = tk.Toplevel(self)
        popup.title("Pair Phone Remote")
        popup.configure(bg="#000000", highlightbackground="#38bdf8", highlightthickness=2)
        popup.geometry("460x500+730+290")
        popup.transient(self)

        tk.Label(popup, text="📱 Scan to Control Pi TV", font=("Sans", 18, "bold"), fg="#ffffff", bg="#000000").pack(pady=(22, 8))
        qr = qrcode.make(url).resize((260, 260))
        self.qr_img_ref = ImageTk.PhotoImage(qr)
        tk.Label(popup, image=self.qr_img_ref, bg="#ffffff", bd=6).pack(pady=10)
        tk.Label(popup, text=url, font=("Sans", 14, "bold"), fg="#38bdf8", bg="#000000").pack(pady=6)
        tk.Button(popup, text="Close", command=popup.destroy, font=("Sans", 13, "bold"),
                  fg="#000000", bg="#ffffff", relief="flat", padx=24, pady=8, cursor="hand2").pack(pady=14)

if __name__ == "__main__":
    app = PiSmartTV()
    app.mainloop()
