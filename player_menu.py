import tkinter as tk
from audio_ctrl import send_mpv_cmd

class PlayerMenu(tk.Toplevel):
    def __init__(self, parent, on_close_cb=None):
        super().__init__(parent)
        self.on_close_cb = on_close_cb
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(bg="#000000", highlightbackground="#38bdf8", highlightthickness=2)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f"420x440+{(sw - 420)//2}+{(sh - 440)//2}")

        tk.Label(self, text="Player Controls", font=("Sans", 16, "bold"), fg="#f8fafc", bg="#000000").pack(pady=(18, 8))
        self.status_var = tk.StringVar(value="Select an adjustment below")
        tk.Label(self, textvariable=self.status_var, font=("Sans", 11), fg="#38bdf8", bg="#000000").pack(pady=(0, 12))

        buttons = [
            ("Play / Pause", lambda: self._cmd(["cycle", "pause"], "Toggled Play/Pause")),
            ("Speed: 1.0x / 1.25x / 1.5x", self._cycle_speed),
            ("Cycle Audio Track", lambda: self._cmd(["cycle", "audio"], "Cycled Audio Track")),
            ("Cycle Subtitles", lambda: self._cmd(["cycle", "sub"], "Cycled Subtitles")),
            ("Aspect Ratio (16:9 / Auto)", self._cycle_aspect),
            ("Stop Playback", self._stop_media),
        ]
        for label, action in buttons:
            tk.Button(self, text=label, command=action, font=("Sans", 12, "bold"), fg="#f1f5f9", bg="#12151e",
                      activebackground="#0284c7", activeforeground="#ffffff", relief="flat", bd=0, pady=9, cursor="hand2").pack(fill="x", padx=24, pady=4)

        tk.Button(self, text="Close Menu", command=self.close_menu, font=("Sans", 12, "bold"), fg="#ffffff", bg="#dc2626",
                  activebackground="#b91c1c", relief="flat", bd=0, pady=9, cursor="hand2").pack(fill="x", padx=24, pady=(12, 16))
        self.speed_idx, self.speeds = 0, [1.0, 1.25, 1.5, 2.0]
        self.aspect_idx, self.aspects = 0, ["-1", "16:9", "4:3", "2.35:1"]
        self.bind("<Escape>", lambda e: self.close_menu())

    def _cmd(self, cmd_list, msg):
        send_mpv_cmd(cmd_list)
        self.status_var.set(msg)

    def _cycle_speed(self):
        self.speed_idx = (self.speed_idx + 1) % len(self.speeds)
        spd = self.speeds[self.speed_idx]
        self._cmd(["set_property", "speed", spd], f"Playback Speed: {spd}x")

    def _cycle_aspect(self):
        self.aspect_idx = (self.aspect_idx + 1) % len(self.aspects)
        asp = self.aspects[self.aspect_idx]
        label = "Auto" if asp == "-1" else asp
        self._cmd(["set_property", "video-aspect-override", asp], f"Aspect Ratio: {label}")

    def _stop_media(self):
        send_mpv_cmd(["quit"])
        self.close_menu()

    def close_menu(self):
        if self.on_close_cb:
            self.on_close_cb()
        self.destroy()
