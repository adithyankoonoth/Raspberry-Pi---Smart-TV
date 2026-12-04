import io, json, os, re, subprocess, tempfile, threading, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
import tkinter as tk
from PIL import Image, ImageTk
from audio_ctrl import get_volume, send_mpv_cmd, set_volume

YTDL_FORMAT = "bestvideo[height<=480][fps<=30][vcodec^=avc1]+bestaudio/best[height<=480][ext=mp4]/best[ext=mp4]"

CATEGORIES = [
    ("🔥 Trending", "trending india latest videos"),
    ("🎵 Music", "latest hit songs music video"),
    ("🌴 Malayalam", "malayalam latest songs trailers"),
    ("💻 Tech", "raspberry pi tech review gadgets"),
    ("🎮 Gaming", "gaming walkthrough highlights"),
    ("🎬 Trailers", "official movie trailer 2026"),
]

class YouTubeView(tk.Frame):
    def __init__(self, parent, osd_bar, on_back_cb):
        super().__init__(parent, bg="#000000")
        self.osd = osd_bar
        self.on_back_cb = on_back_cb
        self.mpv_proc = None
        self.thumb_refs = []
        self.current_items = []
        self.search_gen = 0
        self.play_token = 0
        self.resolved_streams = {}
        self._ydl = None
        self._search_ydl = None
        self._ydl_lock = threading.Lock()
        self._search_lock = threading.Lock()
        self._searching = False
        self._destroyed = False

        threading.Thread(target=self._init_ydl, daemon=True).start()

        self._build_header()
        self._build_chips()
        self._build_results_grid()
        self.after(150, lambda: self.entry.winfo_exists() and self.entry.focus_set())
        self.do_search("trending india latest videos")

    def _init_ydl(self):
        with self._ydl_lock:
            if self._ydl is not None:
                return self._ydl
            try:
                import yt_dlp
                self._ydl = yt_dlp.YoutubeDL({
                    "quiet": True,
                    "no_warnings": True,
                    "noplaylist": True,
                    "format": YTDL_FORMAT,
                    "js_runtimes": {"node": {"path": "/usr/bin/nodejs"}},
                })
            except Exception:
                self._ydl = None
            return self._ydl

    def _init_search_ydl(self):
        with self._search_lock:
            if self._search_ydl is not None:
                return self._search_ydl
            try:
                import yt_dlp
                self._search_ydl = yt_dlp.YoutubeDL({
                    "quiet": True,
                    "no_warnings": True,
                    "extract_flat": "in_playlist",
                    "ignoreerrors": True,
                    "skip_download": True,
                })
            except Exception:
                self._search_ydl = None
            return self._search_ydl

    def _resolve_stream(self, watch_url):
        cached = self.resolved_streams.get(watch_url)
        if cached and (time.time() - cached[1]) < 1800:
            return cached[0]
        ydl = self._init_ydl()
        if ydl is None:
            return watch_url
        try:
            with self._ydl_lock:
                info = ydl.extract_info(watch_url, download=False)
            fmts = info.get("requested_formats") or [info]
            urls = [f["url"] for f in fmts if f and f.get("url")]
            if not urls:
                return watch_url
            if len(urls) == 1:
                resolved = urls[0]
            else:
                parts = [f"%{len(u.encode('utf-8'))}%{u}" for u in urls]
                resolved = "edl://" + ";!new_stream;".join(parts)
            self.resolved_streams[watch_url] = (resolved, time.time())
            return resolved
        except Exception:
            return watch_url

    def _build_header(self):
        bar = tk.Frame(self, bg="#000000", pady=10, padx=48)
        bar.pack(fill="x", pady=(60, 4))

        tk.Button(bar, text="← Home", command=self._go_home, font=("Sans", 13, "bold"),
                  fg="#f8fafc", bg="#141720", activebackground="#272d3d", activeforeground="#ffffff",
                  relief="flat", padx=16, pady=7, cursor="hand2").pack(side="left", padx=(0, 18))

        logo_box = tk.Frame(bar, bg="#dc2626", padx=10, pady=3)
        logo_box.pack(side="left")
        tk.Label(logo_box, text="▶", font=("Sans", 13, "bold"), fg="#ffffff", bg="#dc2626").pack()
        tk.Label(bar, text="YouTube", font=("Sans", 20, "bold"), fg="#ffffff", bg="#000000").pack(side="left", padx=(10, 24))

        self.search_var = tk.StringVar()
        self.entry = tk.Entry(
            bar, textvariable=self.search_var, font=("Sans", 15), width=36,
            bg="#0e1017", fg="#ffffff", insertbackground="#ffffff",
            relief="flat", highlightthickness=1, highlightbackground="#272d3d", highlightcolor="#ffffff"
        )
        self.entry.pack(side="left", ipady=7, padx=(0, 8))
        self.entry.bind("<Return>", lambda e: self.do_search())
        self.entry.bind("<KP_Enter>", lambda e: self.do_search())

        tk.Button(bar, text="🔍 Search", command=self.do_search, font=("Sans", 13, "bold"),
                  fg="#ffffff", bg="#dc2626", activebackground="#b91c1c", relief="flat", padx=18, pady=7, cursor="hand2").pack(side="left", padx=4)
        tk.Button(bar, text="⌨", command=lambda: subprocess.Popen(["matchbox-keyboard"]), font=("Sans", 14, "bold"),
                  fg="#ffffff", bg="#141720", activebackground="#272d3d", relief="flat", padx=12, pady=6, cursor="hand2").pack(side="left", padx=4)

        self.status_var = tk.StringVar(value="")
        tk.Label(bar, textvariable=self.status_var, font=("Sans", 12, "bold"), fg="#38bdf8", bg="#000000").pack(side="right", padx=8)

    def _go_home(self):
        self.stop_video()
        if self.on_back_cb:
            self.on_back_cb()

    def _build_chips(self):
        chips = tk.Frame(self, bg="#000000", padx=48, pady=6)
        chips.pack(fill="x")
        for label, query in CATEGORIES:
            tk.Button(
                chips, text=label, command=lambda q=query: self._pick_cat(q),
                font=("Sans", 12, "bold"), fg="#e2e8f0", bg="#11141c",
                activebackground="#ffffff", activeforeground="#000000",
                relief="flat", highlightthickness=1, highlightbackground="#232836",
                padx=14, pady=6, cursor="hand2"
            ).pack(side="left", padx=(0, 8))

    def _build_results_grid(self):
        wrap = tk.Frame(self, bg="#000000", padx=48, pady=8)
        wrap.pack(fill="both", expand=True)

        self.canvas = tk.Canvas(wrap, bg="#000000", highlightthickness=0)
        sb = tk.Scrollbar(wrap, orient="vertical", command=self.canvas.yview)
        self.list_inner = tk.Frame(self.canvas, bg="#000000")

        self.list_inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        win = self.canvas.create_window((0, 0), window=self.list_inner, anchor="nw")
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfig(win, width=e.width))
        self.canvas.configure(yscrollcommand=sb.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        self.canvas.bind_all("<Button-4>", lambda e: self.canvas.yview_scroll(-3, "units"))
        self.canvas.bind_all("<Button-5>", lambda e: self.canvas.yview_scroll(3, "units"))
        self.canvas.bind_all("<MouseWheel>", lambda e: self.canvas.yview_scroll(int(-1 * (e.delta / 120)), "units"))

    def _pick_cat(self, query):
        self.search_var.set(query)
        self.do_search(query)

    def _fetch_thumb(self, vid):
        if not vid:
            return None
        try:
            url = f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg"
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=3) as resp:
                return Image.open(io.BytesIO(resp.read())).resize((320, 180), Image.Resampling.LANCZOS)
        except Exception:
            return None

    def _parse_entry(self, e):
        if not isinstance(e, dict):
            return None
        vid = e.get("id")
        raw_url = str(e.get("url") or e.get("webpage_url") or "")
        url = raw_url if raw_url.startswith("http") else (f"https://www.youtube.com/watch?v={vid}" if vid else None)
        if not url:
            return None
        dur = e.get("duration")
        dur_str = e.get("duration_string") or (f"{int(dur)//60}:{int(dur)%60:02d}" if isinstance(dur, (int, float)) else "")
        return {
            "id": vid,
            "title": e.get("title") or "Untitled Video",
            "channel": e.get("uploader") or e.get("channel") or "YouTube",
            "duration": dur_str,
            "url": url,
        }

    def _html_search(self, q, limit=9):
        url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(q)
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                "Accept-Language": "en-US,en;q=0.9",
            },
        )
        html = urllib.request.urlopen(req, timeout=8).read().decode("utf-8", "ignore")
        m = re.search(r"var ytInitialData\s*=\s*(\{.*?\});\s*</script>", html, re.S)
        if not m:
            return []
        data = json.loads(m.group(1))
        items, seen = [], set()

        def walk(obj):
            if len(items) >= limit:
                return
            if isinstance(obj, dict):
                vr = obj.get("videoRenderer")
                if isinstance(vr, dict):
                    vid = vr.get("videoId")
                    if vid and vid not in seen:
                        seen.add(vid)
                        title = (
                            "".join(r.get("text", "") for r in vr.get("title", {}).get("runs", []))
                            or vr.get("title", {}).get("simpleText", "")
                        )
                        chan = (
                            "".join(r.get("text", "") for r in vr.get("ownerText", {}).get("runs", []))
                            or "YouTube"
                        )
                        dur = vr.get("lengthText", {}).get("simpleText", "")
                        items.append({
                            "id": vid,
                            "title": title or "Untitled Video",
                            "channel": chan,
                            "duration": dur,
                            "url": f"https://www.youtube.com/watch?v={vid}",
                        })
                else:
                    for v in obj.values():
                        walk(v)
            elif isinstance(obj, list):
                for v in obj:
                    walk(v)

        walk(data)
        return items

    def _log_search(self, msg):
        try:
            with open("/tmp/yt_search.log", "a", encoding="utf-8") as lf:
                lf.write(f"[{time.strftime('%H:%M:%S')}] {msg}\n")
        except Exception:
            pass

    def do_search(self, override_q=None):
        q = (override_q if override_q is not None else self.entry.get()).strip()
        if not q:
            return
        self.search_gen += 1
        gen = self.search_gen
        self._searching = True
        self.status_var.set(f"Searching '{q[:20]}'...")
        for w in self.list_inner.winfo_children():
            w.destroy()
        self.thumb_refs.clear()

        def worker():
            try:
                items = []
                method = "none"
                err_note = ""

                if not q.startswith("http"):
                    try:
                        items = self._html_search(q, limit=9)
                        if items:
                            method = "html"
                    except Exception as exc:
                        err_note = f"html:{exc}"

                if not items:
                    target = q if q.startswith("http") else f"ytsearch9:{q}"
                    s_ydl = self._init_search_ydl()
                    if s_ydl is not None:
                        try:
                            with self._search_lock:
                                info = s_ydl.extract_info(target, download=False)
                            raw_entries = (info.get("entries") if isinstance(info, dict) and "entries" in info else [info]) or []
                            for e in raw_entries:
                                parsed = self._parse_entry(e)
                                if parsed:
                                    items.append(parsed)
                            if items:
                                method = "yt_dlp"
                        except Exception as exc:
                            err_note += f" ydl:{exc}"
                            items = []

                if not items:
                    target = q if q.startswith("http") else f"ytsearch9:{q}"
                    cmd = [
                        "/usr/local/bin/yt-dlp",
                        "--js-runtimes", "node:/usr/bin/nodejs",
                        "--dump-json",
                        "--flat-playlist",
                        "--ignore-errors",
                        "--no-warnings",
                        target,
                    ]
                    res = subprocess.run(cmd, capture_output=True, text=True, timeout=45)
                    for line in res.stdout.splitlines():
                        line = line.strip()
                        if not line.startswith("{"):
                            continue
                        try:
                            parsed = self._parse_entry(json.loads(line))
                        except Exception:
                            parsed = None
                        if parsed:
                            items.append(parsed)
                    if items:
                        method = "cli"
                    elif res.stderr:
                        err_note += f" cli:{res.stderr.strip()[:120]}"

                self._log_search(f"q={q!r} method={method} count={len(items)} err={err_note!r}")

                with ThreadPoolExecutor(max_workers=4) as pool:
                    pils = list(pool.map(lambda it: self._fetch_thumb(it["id"]), items))
                for it, pil in zip(items, pils):
                    it["pil"] = pil

                if gen == self.search_gen and not self._destroyed:
                    self._searching = False
                    self.after(0, lambda: self._render_items(items, gen, q))
            except Exception as exc:
                self._log_search(f"q={q!r} EXCEPTION={exc!r}")
                if gen == self.search_gen and not self._destroyed:
                    self._searching = False
                    self.after(0, lambda e=exc: self.status_var.set(f"Search error: {str(e)[:28]}"))
            finally:
                if gen == self.search_gen:
                    self._searching = False

        threading.Thread(target=worker, daemon=True).start()

    def _prewarm_streams(self, items, gen):
        for it in items[:2]:
            if self._destroyed or gen != self.search_gen or self._searching or self.mpv_proc is not None:
                return
            self._resolve_stream(it["url"])

    def _render_items(self, items, gen=None, query=""):
        if self._destroyed or not self.list_inner.winfo_exists():
            return
        self.current_items = items
        for w in self.list_inner.winfo_children():
            w.destroy()
        self.thumb_refs.clear()

        if not items:
            self.status_var.set(f"No results for '{query[:18]}'")
            tk.Label(self.list_inner, text=f"No videos found for '{query}'. Try another search term.",
                     font=("Sans", 15), fg="#94a3b8", bg="#000000", pady=40).pack()
            return

        self.status_var.set(f"{len(items)} videos — click to play")
        self.canvas.yview_moveto(0)

        for col in range(3):
            self.list_inner.grid_columnconfigure(col, weight=1)

        for idx, item in enumerate(items):
            r, c = divmod(idx, 3)
            card = tk.Frame(self.list_inner, bg="#0c0e14", padx=12, pady=12, cursor="hand2",
                            highlightthickness=2, highlightbackground="#1b202c")
            card.grid(row=r, column=c, padx=10, pady=10, sticky="nsew")

            if item.get("pil"):
                tk_img = ImageTk.PhotoImage(item["pil"])
                self.thumb_refs.append(tk_img)
                img_lbl = tk.Label(card, image=tk_img, bg="#000000")
            else:
                img_lbl = tk.Label(card, text="▶", font=("Sans", 32, "bold"), fg="#ffffff", bg="#141720", width=24, height=7)
            img_lbl.pack(fill="x", pady=(0, 8))

            badge = f" [{item['duration']}]" if item["duration"] else ""
            t_lbl = tk.Label(card, text=f"{item['title']}{badge}", font=("Sans", 13, "bold"),
                             fg="#f8fafc", bg="#0c0e14", wraplength=520, justify="left", anchor="w")
            t_lbl.pack(fill="x")

            c_lbl = tk.Label(card, text=item["channel"], font=("Sans", 11),
                             fg="#8b95a7", bg="#0c0e14", anchor="w")
            c_lbl.pack(fill="x", pady=(4, 0))

            def on_enter(e, cd=card):
                cd.configure(highlightbackground="#ffffff")

            def on_leave(e, cd=card):
                cd.configure(highlightbackground="#1b202c")

            card.bind("<Enter>", on_enter)
            card.bind("<Leave>", on_leave)
            for w in (card, img_lbl, t_lbl, c_lbl):
                w.bind("<Button-1>", lambda e, i=idx: self.play_from_index(i))

        if gen is not None:
            threading.Thread(target=self._prewarm_streams, args=(items, gen), daemon=True).start()

    def play_from_index(self, start_idx):
        self.stop_video()
        if not self.current_items:
            return
        self.play_token += 1
        token = self.play_token
        item = self.current_items[start_idx]
        self.status_var.set(f"Opening player: {item['title'][:28]}...")
        self.update_idletasks()

        # Keep floating OSD active so Back, Play/Pause, Seek, and Volume controls stay accessible
        if self.osd:
            self.osd.set_active(True)

        def launch_resolved():
            target_url = self._resolve_stream(item["url"])
            if self._destroyed or token != self.play_token:
                return
            pl_path = os.path.join(tempfile.gettempdir(), "yt_queue.m3u")
            with open(pl_path, "w", encoding="utf-8") as f:
                f.write("#EXTM3U\n")
                for idx, it in enumerate(self.current_items):
                    if idx == start_idx:
                        entry_url = target_url
                    else:
                        cached = self.resolved_streams.get(it["url"])
                        entry_url = cached[0] if (cached and (time.time() - cached[1]) < 1800) else it["url"]
                    f.write(f"#EXTINF:-1,{it['title']}\n{entry_url}\n")

            def spawn():
                if self._destroyed or token != self.play_token:
                    return
                env = {**os.environ, "DISPLAY": ":0"}
                self.mpv_proc = subprocess.Popen(
                    [
                        "mpv",
                        "--fs",
                        "--osc=yes",
                        "--osd-bar=yes",
                        "--force-window=yes",
                        "--cache=yes",
                        "--cache-secs=30",
                        "--demuxer-readahead-secs=20",
                        "--cache-pause-initial=no",
                        "--cache-pause-wait=1",
                        "--demuxer-max-bytes=24M",
                        "--demuxer-max-back-bytes=12M",
                        "--demuxer-seekable-cache=yes",
                        "--hr-seek=no",
                        f"--playlist={pl_path}",
                        f"--playlist-start={start_idx}",
                    ],
                    env=env,
                )
                self.after(800, lambda: set_volume(get_volume()))
                self.after(1600, lambda: self.osd and not self._destroyed and self.osd.wake())
                self.after(3200, lambda: self.osd and not self._destroyed and self.mpv_proc and self.osd.wake())
                self._watch_mpv_exit()

            self.after(0, spawn)

        cached = self.resolved_streams.get(item["url"])
        if cached and (time.time() - cached[1]) < 1800:
            launch_resolved()
        else:
            threading.Thread(target=launch_resolved, daemon=True).start()

    def _watch_mpv_exit(self):
        if self.mpv_proc is None:
            return
        if self.mpv_proc.poll() is not None:
            self.mpv_proc = None
            self.status_var.set(f"{len(self.current_items)} videos — click to play")
            if self.osd and not self._destroyed:
                self.osd.set_active(True)
            return
        self.after(500, self._watch_mpv_exit)

    def stop_video(self):
        send_mpv_cmd(["quit"])
        if self.mpv_proc and self.mpv_proc.poll() is None:
            self.mpv_proc.terminate()
            self.mpv_proc = None
        subprocess.run(["pkill", "-x", "mpv"], check=False)

    def cleanup(self):
        self._destroyed = True
        self.stop_video()
