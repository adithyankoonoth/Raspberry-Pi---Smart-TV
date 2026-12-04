import json, os, re, socket, subprocess

MPV_SOCKET = "/tmp/mpvsocket"

def send_mpv_cmd(cmd_list):
    if not os.path.exists(MPV_SOCKET):
        return None
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(0.35)
            s.connect(MPV_SOCKET)
            s.sendall((json.dumps({"command": cmd_list}) + "\n").encode("utf-8"))
            data = s.recv(1024).decode("utf-8", errors="ignore")
            return json.loads(data.splitlines()[0]) if data else None
    except Exception:
        return None

def get_volume():
    try:
        out = subprocess.check_output(["amixer", "get", "Master"], text=True, stderr=subprocess.DEVNULL)
        if "[off]" in out:
            return 0
        m = re.search(r"\[(\d+)%\]", out)
        if m:
            return int(m.group(1))
    except Exception:
        pass
    return 80

def set_volume(pct):
    pct = max(0, min(100, int(pct)))
    try:
        if pct == 0:
            subprocess.run(["amixer", "-q", "sset", "Master", "0%", "mute"], check=False)
            send_mpv_cmd(["set_property", "mute", True])
            send_mpv_cmd(["set_property", "volume", 0])
        else:
            subprocess.run(["amixer", "-q", "sset", "Master", f"{pct}%", "unmute"], check=False)
            send_mpv_cmd(["set_property", "mute", False])
            send_mpv_cmd(["set_property", "volume", pct])
    except Exception:
        pass
    return pct

def change_volume(delta):
    return set_volume(get_volume() + delta)
