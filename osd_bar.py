import tkinter as tk
from audio_ctrl import change_volume, get_volume, send_mpv_cmd, set_volume
from player_menu import PlayerMenu

class FloatingOSD(tk.Toplevel):
    def __init__(self, parent, on_back_cb):
        super().__init__(parent)
        self.parent = parent
        self.on_back_cb = on_back_cb
        self.active = False
        self.visible = False
        self.hide_after_id = None
        self.last_xy = None

        self.overrideredirect(True)
        self.configure(bg="#000000", highlightbackground="#1f2430", highlightthickness=1)
        self.geometry("1920x54+0+0")
        self.attributes("-topmost", True)

        btn_cfg = dict(
            font=("Sans", 12, "bold"),
            fg="#f8fafc",
            bg="#141720",
            activebackground="#0284c7",
            activeforeground="#ffffff",
            relief="flat",
            bd=0,
            padx=16,
            pady=7,
            cursor="hand2",
        )

        # Left: Navigation & Player Menu
        tk.Button(self, text="← Back", command=self._handle_back, **btn_cfg).pack(side="left", padx=(24, 8), pady=6)
        tk.Button(self, text="☰ Menu", command=self._open_menu, **btn_cfg).pack(side="left", padx=8, pady=6)

        # Right: HDMI Audio Controls
        tk.Button(self, text="Vol +", command=lambda: self._adjust_vol(5), **btn_cfg).pack(side="right", padx=(6, 24), pady=6)
        self.vol_lbl = tk.Label(self, text=f"🔊 {get_volume()}%", font=("Sans", 12, "bold"), fg="#38bdf8", bg="#000000", width=11)
        self.vol_lbl.pack(side="right", padx=6)
        tk.Button(self, text="Vol -", command=lambda: self._adjust_vol(-5), **btn_cfg).pack(side="right", padx=6, pady=6)
        tk.Button(self, text="🔇", command=self._toggle_mute, **btn_cfg).pack(side="right", padx=6, pady=6)

        # Center: Media Playback & Seek Controls
        center_box = tk.Frame(self, bg="#000000")
        center_box.place(relx=0.5, rely=0.5, anchor="center")
        tk.Button(center_box, text="⏪ -10s", command=lambda: self._media_cmd(["seek", -10]), **btn_cfg).pack(side="left", padx=6)
        tk.Button(center_box, text="⏯ Play/Pause", command=lambda: self._media_cmd(["cycle", "pause"]), **btn_cfg).pack(side="left", padx=6)
        tk.Button(center_box, text="⏩ +10s", command=lambda: self._media_cmd(["seek", 10]), **btn_cfg).pack(side="left", padx=6)

        self.withdraw()
        self._poll_pointer()

    def _media_cmd(self, cmd_list):
        send_mpv_cmd(cmd_list)
        self.wake()

    def refresh_volume_label(self):
        v = get_volume()
        if v == 0:
            self.vol_lbl.configure(text="🔇 MUTED", fg="#f87171")
        else:
            self.vol_lbl.configure(text=f"🔊 {v}%", fg="#38bdf8")

    def _adjust_vol(self, delta):
        change_volume(delta)
        self.refresh_volume_label()
        self.wake()

    def _toggle_mute(self):
        set_volume(0 if get_volume() > 0 else 80)
        self.refresh_volume_label()
        self.wake()

    def _handle_back(self):
        self.set_active(False)
        if self.on_back_cb:
            self.on_back_cb()

    def _open_menu(self):
        self.wake()
        PlayerMenu(self.parent)

    def set_active(self, enabled):
        self.active = bool(enabled)
        if self.active:
            self.wake()
        else:
            if self.hide_after_id:
                self.after_cancel(self.hide_after_id)
                self.hide_after_id = None
            self.visible = False
            self.withdraw()

    def wake(self):
        if not self.active:
            return
        self.refresh_volume_label()
        if not self.visible:
            self.deiconify()
            self.visible = True
        self.lift()
        self.attributes("-topmost", True)
        if self.hide_after_id:
            self.after_cancel(self.hide_after_id)
        self.hide_after_id = self.after(4500, self._auto_hide)

    def _auto_hide(self):
        if not self.active:
            return
        try:
            _, py = self.parent.winfo_pointerxy()
            if py <= 60:
                self.hide_after_id = self.after(2500, self._auto_hide)
                return
        except Exception:
            pass
        self.visible = False
        self.withdraw()

    def _poll_pointer(self):
        try:
            xy = self.parent.winfo_pointerxy()
            if self.active and self.last_xy is not None and xy != self.last_xy:
                self.wake()
            self.last_xy = xy
        except Exception:
            pass
        self.after(200, self._poll_pointer)
