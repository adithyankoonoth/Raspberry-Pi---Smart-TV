import os, subprocess
from pathlib import Path
from urllib.parse import unquote
from flask import Flask, jsonify, render_template_string, request
from werkzeug.utils import secure_filename
from audio_ctrl import change_volume, send_mpv_cmd, set_volume

TRANSFER_DIR = os.path.expanduser("~/Videos/Phone_Transfers")
UPLOAD_SIGNAL = Path("/tmp/pitv_last_upload")
os.makedirs(TRANSFER_DIR, exist_ok=True)
app = Flask(__name__)

REMOTE_HTML = """<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no"><title>Pi Smart TV</title><style>body{font-family:system-ui,sans-serif;background:#0b1120;color:#f8fafc;margin:0;padding:16px}h2{margin:0 0 12px;color:#38bdf8}.card{background:#1e293b;border-radius:14px;padding:14px;margin-bottom:14px}.row{display:flex;gap:8px;margin-top:8px}button{flex:1;background:#0284c7;color:#fff;border:none;border-radius:10px;padding:13px;font-size:15px;font-weight:600;cursor:pointer}button:disabled{opacity:.55;cursor:not-allowed}button.sec{background:#334155}button.red{background:#dc2626}input{width:100%;box-sizing:border-box;padding:12px;border-radius:10px;border:1px solid #475569;background:#0f172a;color:#fff;font-size:15px}#pad{height:170px;background:#0f172a;border:2px dashed #38bdf8;border-radius:14px;display:flex;align-items:center;justify-content:center;color:#94a3b8;touch-action:none;user-select:none}.prog-wrap{display:none;margin-top:10px;background:#0f172a;border:1px solid #334155;border-radius:10px;height:22px;overflow:hidden;position:relative}.prog-bar{height:100%;width:0%;background:linear-gradient(90deg,#0284c7,#38bdf8);transition:width .12s ease}.prog-txt{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;font-size:12px;font-weight:700;color:#f8fafc}.file-row{display:flex;align-items:center;justify-content:space-between;gap:8px;background:#0f172a;padding:10px 12px;border-radius:10px;margin-top:8px}.file-name{font-size:13px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:1}.play-btn{flex:0 0 auto;padding:8px 12px;font-size:13px}</style></head><body><h2>Pi Smart TV Remote</h2><div class="card"><strong>Touchpad</strong><div id="pad" style="margin-top:8px">Swipe Here</div><div class="row"><button class="sec" onclick="cmd('back')">Back / Esc</button><button class="sec" onclick="cmd('pause')">Play/Pause</button></div></div><div class="card"><strong>Volume</strong><div class="row"><button class="sec" onclick="vol(-5)">Vol -</button><button class="red" onclick="vol(0)">Mute</button><button class="sec" onclick="vol(5)">Vol +</button></div></div><div class="card"><strong>Cast URL / Type Text</strong><input id="txt" type="text" placeholder="YouTube URL or text..."><div class="row"><button onclick="castUrl()">Play on TV</button><button class="sec" onclick="typeText()">Send Text</button></div></div><div class="card"><strong>Upload File to TV</strong><input id="fileInput" type="file" style="margin-top:8px"><div class="row"><button id="upBtn" onclick="uploadFile()">Upload to TV</button></div><div id="progWrap" class="prog-wrap"><div id="progBar" class="prog-bar"></div><div id="progTxt" class="prog-txt">0%</div></div><div id="upStatus" style="margin-top:8px;font-size:13px;color:#38bdf8"></div><div id="fileList" style="margin-top:8px"></div></div><script>const pad=document.getElementById("pad");let lx=null,ly=null,mv=false;pad.addEventListener("touchstart",e=>{const t=e.touches[0];lx=t.clientX;ly=t.clientY;mv=false});pad.addEventListener("touchmove",e=>{e.preventDefault();const t=e.touches[0];const dx=Math.round((t.clientX-lx)*2.2),dy=Math.round((t.clientY-ly)*2.2);lx=t.clientX;ly=t.clientY;if(dx||dy){mv=true;fetch("/api/mouse",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({dx,dy})})}});pad.addEventListener("touchend",()=>{if(!mv)fetch("/api/mouse",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({click:true})})});function cmd(a){fetch("/api/control",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({action:a})})}function vol(d){fetch("/api/volume",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({delta:d})})}function castUrl(){const u=document.getElementById("txt").value.trim();if(!u)return;fetch("/api/cast",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({url:u})});document.getElementById("txt").value=""}function typeText(){const t=document.getElementById("txt").value;if(!t)return;fetch("/api/type",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({text:t})});document.getElementById("txt").value=""}function fmtMB(b){return(b/1048576).toFixed(1)}function loadFiles(){fetch("/api/files").then(r=>r.json()).then(d=>{const el=document.getElementById("fileList");el.innerHTML="";(d.files||[]).slice(0,6).forEach(f=>{const row=document.createElement("div");row.className="file-row";const nm=document.createElement("span");nm.className="file-name";nm.textContent=f.name+" ("+f.mb+" MB)";const btn=document.createElement("button");btn.className="play-btn";btn.textContent="▶ Play";btn.onclick=()=>playFile(f.name);row.appendChild(nm);row.appendChild(btn);el.appendChild(row)})}).catch(()=>{})}function playFile(name){fetch("/api/play",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({filename:name})});document.getElementById("upStatus").textContent="Playing on TV: "+name}function uploadFile(){const fi=document.getElementById("fileInput");if(!fi.files.length)return;const f=fi.files[0],x=new XMLHttpRequest(),pw=document.getElementById("progWrap"),pb=document.getElementById("progBar"),pt=document.getElementById("progTxt"),s=document.getElementById("upStatus"),btn=document.getElementById("upBtn");pw.style.display="block";pb.style.width="0%";pb.style.background="linear-gradient(90deg,#0284c7,#38bdf8)";pt.textContent="0%";s.style.color="#38bdf8";s.textContent="Starting upload: "+f.name;btn.disabled=true;x.upload.onprogress=e=>{if(e.lengthComputable&&e.total>0){const c=Math.min(100,Math.round((e.loaded/e.total)*100));pb.style.width=c+"%";pt.textContent=c+"%";s.textContent="Uploading "+f.name+": "+fmtMB(e.loaded)+" / "+fmtMB(e.total)+" MB"}};x.onload=()=>{btn.disabled=false;if(x.status===200){pb.style.width="100%";pb.style.background="#22c55e";pt.textContent="100%";s.style.color="#4ade80";s.textContent="Saved "+f.name+" — TV list refreshed!";fi.value="";loadFiles()}else{s.style.color="#f87171";s.textContent="Upload failed (HTTP "+x.status+")"}};x.onerror=()=>{btn.disabled=false;s.style.color="#f87171";s.textContent="Upload error — check Wi-Fi connection"};x.onabort=()=>{btn.disabled=false;s.style.color="#f87171";s.textContent="Upload cancelled"};x.open("POST","/api/upload");x.setRequestHeader("X-Filename",encodeURIComponent(f.name));x.send(f)}loadFiles()</script></body></html>"""

@app.route("/")
def index():
    return render_template_string(REMOTE_HTML)

@app.route("/api/mouse", methods=["POST"])
def mouse():
    d = request.get_json(silent=True) or {}
    env = {**os.environ, "DISPLAY": ":0"}
    if d.get("click"):
        subprocess.Popen(["xdotool", "click", "1"], env=env)
    else:
        subprocess.Popen(["xdotool", "mousemove_relative", "--", str(int(d.get("dx", 0))), str(int(d.get("dy", 0)))], env=env)
    return jsonify(ok=True)

@app.route("/api/type", methods=["POST"])
def type_text():
    t = (request.get_json(silent=True) or {}).get("text", "")
    if t:
        subprocess.Popen(["xdotool", "type", "--delay", "20", t], env={**os.environ, "DISPLAY": ":0"})
    return jsonify(ok=True)

@app.route("/api/control", methods=["POST"])
def control():
    a = (request.get_json(silent=True) or {}).get("action", "")
    if a == "pause":
        send_mpv_cmd(["cycle", "pause"])
    elif a == "back":
        send_mpv_cmd(["quit"])
        subprocess.Popen(["xdotool", "key", "Escape"], env={**os.environ, "DISPLAY": ":0"})
    return jsonify(ok=True)

@app.route("/api/volume", methods=["POST"])
def volume():
    d = int((request.get_json(silent=True) or {}).get("delta", 0))
    return jsonify(volume=set_volume(0) if d == 0 else change_volume(d))

@app.route("/api/cast", methods=["POST"])
def cast():
    u = (request.get_json(silent=True) or {}).get("url", "").strip()
    if u:
        send_mpv_cmd(["quit"])
        subprocess.run(["pkill", "-x", "mpv"], check=False)
        subprocess.Popen(["mpv", "--fs", "--osc=yes", u], env={**os.environ, "DISPLAY": ":0"})
    return jsonify(ok=True)

@app.route("/api/files", methods=["GET"])
def list_files():
    items = sorted(
        [p for p in Path(TRANSFER_DIR).iterdir() if p.is_file() and not p.name.startswith(".")],
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    return jsonify(files=[{"name": p.name, "mb": f"{p.stat().st_size / 1048576:.1f}"} for p in items])

@app.route("/api/play", methods=["POST"])
def play_file():
    fname = os.path.basename((request.get_json(silent=True) or {}).get("filename", ""))
    target = Path(TRANSFER_DIR) / fname
    if not fname or not target.is_file():
        return jsonify(ok=False, error="File not found"), 404
    send_mpv_cmd(["quit"])
    subprocess.run(["pkill", "-x", "mpv"], check=False)
    subprocess.Popen(["mpv", "--fs", "--osc=yes", "--hwdec=auto-copy", "--vd-lavc-skiploopfilter=all", "--no-ytdl", str(target)], env={**os.environ, "DISPLAY": ":0"})
    return jsonify(ok=True, filename=fname)

@app.route("/api/upload", methods=["POST"])
def upload():
    fname = secure_filename(unquote(request.headers.get("X-Filename", "upload.mp4"))) or "upload.bin"
    final_path = os.path.join(TRANSFER_DIR, fname)
    tmp_path = os.path.join(TRANSFER_DIR, f".{fname}.part")
    try:
        with open(tmp_path, "wb") as f:
            while True:
                chunk = request.stream.read(65536)
                if not chunk:
                    break
                f.write(chunk)
        os.replace(tmp_path, final_path)
        UPLOAD_SIGNAL.write_text(fname, encoding="utf-8")
    except Exception as exc:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        return jsonify(ok=False, error=str(exc)), 500
    return jsonify(ok=True, filename=fname)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, threaded=True)
