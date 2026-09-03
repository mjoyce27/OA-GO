"""
Local web app for reviewing trimmed video segments.

Pick a subject, a camera session (near/far), and a segment, then play all
3 cameras of that segment side-by-side, synchronized.

Run this file, then open http://127.0.0.1:5057 in a browser.
"""

from pathlib import Path

from flask import Flask, abort, jsonify, render_template_string, send_file

BASE_DIR = Path(r"G:\Shared drives\HIT\A_OA-GO\Data")
PORT = 5057

SESSIONS = {
    "near": {"folder": "session_NearCams", "cams": ["Cam1b", "Cam2b", "Cam3b"]},
    "far": {"folder": "session_FarCams", "cams": ["Cam4b", "Cam5b", "Cam7b"]},
}

app = Flask(__name__)


def cam_dir(subject: str, session: str, cam: str) -> Path:
    return BASE_DIR / subject / SESSIONS[session]["folder"] / cam / "InputMedia"


@app.route("/")
def index():
    return render_template_string(INDEX_HTML, sessions=SESSIONS)


@app.route("/api/subjects")
def api_subjects():
    subjects = [
        d.name for d in sorted(BASE_DIR.iterdir())
        if d.is_dir() and any((d / s["folder"]).exists() for s in SESSIONS.values())
    ]
    return jsonify(subjects)


@app.route("/api/segments/<subject>/<session>")
def api_segments(subject, session):
    if session not in SESSIONS:
        abort(404)

    segment_sets = []
    for cam in SESSIONS[session]["cams"]:
        d = cam_dir(subject, session, cam)
        if not d.exists():
            return jsonify([])
        segment_sets.append({p.name for p in d.iterdir() if p.is_dir()})

    common = sorted(set.intersection(*segment_sets)) if segment_sets else []
    return jsonify(common)


@app.route("/video/<subject>/<session>/<cam>/<segment>")
def video(subject, session, cam, segment):
    if session not in SESSIONS or cam not in SESSIONS[session]["cams"]:
        abort(404)

    path = cam_dir(subject, session, cam) / segment / f"{segment}.MP4"
    if not path.exists():
        abort(404)

    return send_file(path, conditional=True)


INDEX_HTML = """
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>Video Segment Review</title>
<style>
  body { font-family: sans-serif; margin: 20px; background: #1e1e1e; color: #eee; }
  .controls { display: flex; gap: 16px; align-items: center; margin-bottom: 16px; flex-wrap: wrap; }
  select, button { font-size: 14px; padding: 4px 8px; }
  .grid { display: flex; gap: 12px; }
  .cam { flex: 1; min-width: 0; }
  .cam h3 { margin: 4px 0; font-size: 14px; text-align: center; color: #aaa; }
  video { width: 100%; background: #000; display: block; }
  .playbar { display: flex; align-items: center; gap: 12px; margin-top: 16px; }
  .playbar input[type=range] { flex: 1; }
  #status { color: #f77; margin-top: 8px; }
</style>
</head>
<body>

<div class="controls">
  <label>Subject: <select id="subject"></select></label>
  <label>Session: <select id="session">
    <option value="near">Near</option>
    <option value="far">Far</option>
  </select></label>
  <label>Segment: <select id="segment"></select></label>
</div>

<div class="grid" id="grid"></div>

<div class="playbar">
  <button id="playBtn">Play</button>
  <input type="range" id="seek" min="0" max="100" value="0" step="0.01">
  <span id="time">0:00 / 0:00</span>
</div>

<div id="status"></div>

<script>
const subjectSel = document.getElementById("subject");
const sessionSel = document.getElementById("session");
const segmentSel = document.getElementById("segment");
const grid = document.getElementById("grid");
const playBtn = document.getElementById("playBtn");
const seek = document.getElementById("seek");
const timeLabel = document.getElementById("time");
const statusEl = document.getElementById("status");

const CAMS = { near: ["Cam1b", "Cam2b", "Cam3b"], far: ["Cam4b", "Cam5b", "Cam7b"] };

let videos = [];
let master = null;
let driftInterval = null;

function fmtTime(s) {
  if (!isFinite(s)) return "0:00";
  const m = Math.floor(s / 60);
  const sec = Math.floor(s % 60);
  return `${m}:${sec.toString().padStart(2, "0")}`;
}

function buildGrid(session) {
  grid.innerHTML = "";
  videos = [];
  for (const cam of CAMS[session]) {
    const wrap = document.createElement("div");
    wrap.className = "cam";
    const h = document.createElement("h3");
    h.textContent = cam;
    const v = document.createElement("video");
    v.muted = true;
    v.preload = "auto";
    v.playsInline = true;
    wrap.appendChild(h);
    wrap.appendChild(v);
    grid.appendChild(wrap);
    videos.push(v);
  }
  master = videos[0];
}

async function loadSubjects() {
  const subjects = await (await fetch("/api/subjects")).json();
  subjectSel.innerHTML = subjects.map(s => `<option value="${s}">${s}</option>`).join("");
}

async function loadSegments() {
  const subject = subjectSel.value;
  const session = sessionSel.value;
  if (!subject) return;
  const segments = await (await fetch(`/api/segments/${subject}/${session}`)).json();
  segmentSel.innerHTML = segments.map(s => `<option value="${s}">${s}</option>`).join("");
  loadVideos();
}

function loadVideos() {
  const subject = subjectSel.value;
  const session = sessionSel.value;
  const segment = segmentSel.value;
  statusEl.textContent = "";
  if (!subject || !segment) return;

  buildGrid(session);

  playBtn.textContent = "Play";
  seek.value = 0;
  timeLabel.textContent = "0:00 / 0:00";
  if (driftInterval) clearInterval(driftInterval);

  const loadPromises = videos.map((v, i) => {
    const cam = CAMS[session][i];
    v.src = `/video/${subject}/${session}/${cam}/${segment}`;
    return new Promise((resolve) => {
      v.onloadedmetadata = resolve;
      v.onerror = () => { statusEl.textContent = `Failed to load ${cam}/${segment}`; resolve(); };
    });
  });

  Promise.all(loadPromises).then(() => {
    seek.max = master.duration || 0;
    timeLabel.textContent = `0:00 / ${fmtTime(master.duration)}`;

    master.ontimeupdate = () => {
      seek.value = master.currentTime;
      timeLabel.textContent = `${fmtTime(master.currentTime)} / ${fmtTime(master.duration)}`;
    };
    master.onended = () => {
      videos.forEach(v => v.pause());
      playBtn.textContent = "Play";
      if (driftInterval) clearInterval(driftInterval);
    };
  });
}

playBtn.addEventListener("click", async () => {
  if (!master) return;
  if (master.paused) {
    const t = master.currentTime;
    videos.forEach(v => { v.currentTime = t; });
    await Promise.all(videos.map(v => v.play()));
    playBtn.textContent = "Pause";
    driftInterval = setInterval(() => {
      for (const v of videos) {
        if (Math.abs(v.currentTime - master.currentTime) > 0.05) {
          v.currentTime = master.currentTime;
        }
      }
    }, 300);
  } else {
    videos.forEach(v => v.pause());
    playBtn.textContent = "Play";
    if (driftInterval) clearInterval(driftInterval);
  }
});

seek.addEventListener("input", () => {
  const t = parseFloat(seek.value);
  videos.forEach(v => { v.currentTime = t; });
  timeLabel.textContent = `${fmtTime(t)} / ${fmtTime(master ? master.duration : 0)}`;
});

subjectSel.addEventListener("change", loadSegments);
sessionSel.addEventListener("change", loadSegments);
segmentSel.addEventListener("change", loadVideos);

loadSubjects().then(loadSegments);
</script>

</body>
</html>
"""

if __name__ == "__main__":
    app.run(port=PORT, threaded=True)
