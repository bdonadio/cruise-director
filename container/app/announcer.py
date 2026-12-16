"""Ship-style announcer.

Takes a voice recording (e.g. from an iPhone Shortcut), prepends a chime,
converts it to an Alexa-compatible MP3, and hands the clip URLs to Home
Assistant via webhook, which plays it on Echos (public URL via Tailscale
Funnel) and local speakers (LAN URL).

Also accepts text announcements (Alexa custom skill, or POST /announce/text):
Echos speak the text natively after the chime; local speakers get chime + HA TTS.

Two listeners:
  - private (LAN/tailnet, PRIVATE_PORT): POST /announce, POST /announce/text,
    GET /clips/<id>.mp3, GET /chimes/<name>.mp3, GET /health
  - public  (127.0.0.1 only, PUBLIC_PORT, fronted by Tailscale Funnel):
    GET /clips/<id>.mp3, GET /chimes/<name>.mp3, POST /alexa (signature-verified)
"""

import json
import logging
import os
import random
import re
import secrets
import subprocess
import tempfile
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import alexa_skill

DATA = Path(os.environ.get("DATA_DIR", "/data"))
CHIMES = DATA / "chimes"
CLIPS = DATA / "clips"
ALEXA_CHIMES = DATA / "chimes-alexa"  # chimes re-encoded to Alexa spec, served for SSML
TOKEN = os.environ["ANNOUNCE_TOKEN"]
HA_WEBHOOK_URL = os.environ["HA_WEBHOOK_URL"]
PUBLIC_BASE_URL = os.environ["PUBLIC_BASE_URL"].rstrip("/")
LOCAL_BASE_URL = os.environ["LOCAL_BASE_URL"].rstrip("/")
PRIVATE_PORT = int(os.environ.get("PRIVATE_PORT", "8095"))
PUBLIC_PORT = int(os.environ.get("PUBLIC_PORT", "8096"))
DEFAULT_CHIME = os.environ.get("DEFAULT_CHIME", "default")
CLIP_TTL = int(os.environ.get("CLIP_TTL_SECONDS", "900"))
ALEXA_SKILL_ID = os.environ.get("ALEXA_SKILL_ID", "").strip()
MAX_UPLOAD = 25 * 1024 * 1024
MAX_TEXT = 500
MAX_SECONDS = 60  # recording cap; Alexa's hard limit is 240s total

CLIP_RE = re.compile(r"^/clips/([A-Za-z0-9_-]{20,64})\.mp3$")
CHIME_RE = re.compile(r"^/chimes/([A-Za-z0-9_-]{1,64})\.mp3$")
NAME_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")

log = logging.getLogger("announcer")


def find_chime(name):
    if not NAME_RE.match(name or ""):
        return None
    for path in CHIMES.glob(f"{name}.*"):
        return path
    return None


def ensure_default_chime():
    """Synthesize a three-note descending chime if no default exists."""
    if find_chime("default"):
        return
    notes = [(1046.5, 0.0), (830.6, 0.45), (659.3, 0.9)]  # C6, G#5, E5
    expr = "+".join(
        f"0.3*sin(2*PI*{f}*(t-{d}))*exp(-3.5*(t-{d}))*gte(t,{d})" for f, d in notes
    )
    subprocess.run(
        ["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-f", "lavfi",
         "-i", f"aevalsrc='{expr}':s=24000:d=2.4", "-ac", "1",
         "-codec:a", "libmp3lame", "-b:a", "48k", str(CHIMES / "default.mp3")],
        check=True,
    )
    log.info("generated default chime")


def alexa_chime(chime, name=None):
    """Alexa-spec copy of a chime (cached by source mtime). Returns (path, seconds)."""
    ALEXA_CHIMES.mkdir(exist_ok=True)
    out = ALEXA_CHIMES / f"{name or chime.stem}.mp3"
    if not out.exists() or out.stat().st_mtime < chime.stat().st_mtime:
        subprocess.run(
            ["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", str(chime),
             "-map", "0:a:0", "-vn", "-map_metadata", "-1", "-id3v2_version", "0",
             "-ac", "1", "-ar", "24000", "-codec:a", "libmp3lame", "-b:a", "48k", str(out)],
            check=True, timeout=60,
        )
    seconds = float(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out)],
        check=True, capture_output=True, text=True,
    ).stdout.strip())
    return out, seconds


def random_outro(folder):
    """Random sound from DATA/<folder> (e.g. "horns"), as an Alexa-spec copy, or None."""
    if not NAME_RE.match(folder or "") or folder in ("chimes", "chimes-alexa", "clips"):
        return None
    files = [p for p in (DATA / folder).glob("*") if p.is_file() and not p.name.startswith(".")]
    if not files:
        return None
    src = random.choice(files)
    safe = re.sub(r"[^A-Za-z0-9_-]", "_", src.stem)[:48]
    return alexa_chime(src, f"{folder}-{safe}")


def announce_text(message, chime_name=None, targets="all", outro=None):
    chime = find_chime(chime_name or DEFAULT_CHIME) or find_chime(DEFAULT_CHIME) or find_chime("default")
    path, seconds = alexa_chime(chime)
    extra = {}
    picked = random_outro(outro) if outro else None
    if picked:
        extra = {"outro_public_url": f"{PUBLIC_BASE_URL}/chimes/{picked[0].name}",
                 "outro_local_url": f"{LOCAL_BASE_URL}/chimes/{picked[0].name}",
                 "outro": picked[0].stem}
    notify_ha({
        **extra,
        "kind": "text",
        "message": message[:MAX_TEXT],
        "chime_public_url": f"{PUBLIC_BASE_URL}/chimes/{path.name}",
        "chime_local_url": f"{LOCAL_BASE_URL}/chimes/{path.name}",
        "chime_seconds": round(seconds, 2),
        "targets": targets,
        "chime": chime.stem,
    })
    log.info("text announcement (chime=%s outro=%s targets=%s): %s", chime.stem,
             extra.get("outro"), targets, message[:MAX_TEXT])


def build_clip(recording, chime, out):
    """chime + 0.3s gap + trimmed/normalized recording -> Alexa-spec MP3."""
    fmt = "aresample=24000,aformat=sample_fmts=fltp:channel_layouts=mono"
    trim = "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.1"
    graph = (
        f"[0:a]{fmt}[c];"
        f"anullsrc=r=24000:cl=mono,atrim=duration=0.3[g];"
        f"[1:a]{fmt},highpass=f=80,{trim},areverse,{trim},areverse,"
        f"atrim=duration={MAX_SECONDS},loudnorm=I=-16:TP=-1.5[v];"
        f"[c][g][v]concat=n=3:v=0:a=1,alimiter=limit=0.95[out]"
    )
    subprocess.run(
        ["ffmpeg", "-nostdin", "-loglevel", "error", "-y",
         "-i", str(chime), "-i", str(recording),
         "-filter_complex", graph, "-map", "[out]",
         "-ac", "1", "-ar", "24000", "-codec:a", "libmp3lame", "-b:a", "48k",
         str(out)],
        check=True, timeout=60,
    )


def notify_ha(payload):
    req = urllib.request.Request(
        HA_WEBHOOK_URL, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"}, method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        resp.read()


def cleanup_loop():
    while True:
        cutoff = time.time() - CLIP_TTL
        for clip in CLIPS.glob("*.mp3"):
            try:
                if clip.stat().st_mtime < cutoff:
                    clip.unlink()
            except FileNotFoundError:
                pass
        time.sleep(60)


class BaseHandler(BaseHTTPRequestHandler):
    server_version = "announcer"
    sys_version = ""

    def log_message(self, fmt, *args):
        log.info("%s %s", self.address_string(), fmt % args)

    def send_json(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def serve_clip(self, head=False):
        req_path = urlparse(self.path).path
        m = CLIP_RE.match(req_path)
        c = CHIME_RE.match(req_path)
        path = CLIPS / f"{m.group(1)}.mp3" if m else ALEXA_CHIMES / f"{c.group(1)}.mp3" if c else None
        if not path or not path.is_file():
            self.send_error(404)
            return
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "audio/mpeg")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if not head:
            self.wfile.write(data)

    def do_GET(self):
        self.serve_clip()

    def do_HEAD(self):
        self.serve_clip(head=True)


class PublicHandler(BaseHandler):
    """Internet-facing via Funnel: clip/chime downloads and the verified Alexa skill endpoint."""

    def do_POST(self):
        if urlparse(self.path).path != "/alexa":
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length") or 0)
        if not 0 < length <= 64 * 1024:
            self.send_error(400)
            return
        body = self.rfile.read(length)
        try:
            req = alexa_skill.verify_request(self.headers, body, ALEXA_SKILL_ID)
        except Exception as err:
            log.warning("rejected /alexa request: %s", err)
            self.send_error(400)
            return
        try:
            self.send_json(200, alexa_skill.handle(req, announce_text))
        except Exception:
            log.exception("alexa skill handler failed")
            self.send_json(200, {"version": "1.0", "response": {
                "outputSpeech": {"type": "PlainText", "text": "Sorry, the announcement failed."},
                "shouldEndSession": True}})


class PrivateHandler(BaseHandler):
    def do_GET(self):
        if urlparse(self.path).path == "/health":
            self.send_json(200, {"ok": True})
        else:
            self.serve_clip()

    def do_POST(self):
        url = urlparse(self.path)
        if url.path not in ("/announce", "/announce/text"):
            self.send_error(404)
            return
        auth = self.headers.get("Authorization", "")
        supplied = auth.removeprefix("Bearer ").strip() or self.headers.get("X-Announce-Token", "")
        if not secrets.compare_digest(supplied, TOKEN):
            self.send_json(401, {"ok": False, "error": "bad token"})
            return
        if url.path == "/announce/text":
            self.announce_text_request(url)
            return
        length = int(self.headers.get("Content-Length") or 0)
        if not 0 < length <= MAX_UPLOAD:
            self.send_json(400, {"ok": False, "error": "missing or oversized body"})
            return
        query = {k: v[0] for k, v in parse_qs(url.query).items()}
        chime_name = query.get("chime", DEFAULT_CHIME)
        chime = find_chime(chime_name) or find_chime(DEFAULT_CHIME) or find_chime("default")
        targets = query.get("targets", "all")

        body = self.rfile.read(length)
        clip_id = secrets.token_urlsafe(24)
        out = CLIPS / f"{clip_id}.mp3"
        try:
            with tempfile.NamedTemporaryFile(dir=DATA, suffix=".upload") as tmp:
                tmp.write(body)
                tmp.flush()
                build_clip(tmp.name, chime, out)
        except subprocess.CalledProcessError:
            log.exception("ffmpeg failed")
            self.send_json(422, {"ok": False, "error": "could not process audio"})
            return

        payload = {
            "public_url": f"{PUBLIC_BASE_URL}/clips/{clip_id}.mp3",
            "local_url": f"{LOCAL_BASE_URL}/clips/{clip_id}.mp3",
            "targets": targets,
            "chime": chime.stem,
        }
        try:
            notify_ha(payload)
        except Exception as err:
            log.exception("Home Assistant webhook failed")
            self.send_json(502, {"ok": False, "error": f"home assistant: {err}"})
            return
        log.info("announced %s (chime=%s targets=%s)", clip_id, chime.stem, targets)
        self.send_json(200, {"ok": True, "chime": chime.stem, "targets": targets})

    def announce_text_request(self, url):
        """Body: JSON {"message", "chime", "targets", "outro"} or plain text.

        outro: a folder under /data (e.g. "horns"); one file from it is picked at
        random and played after the message.
        """
        length = int(self.headers.get("Content-Length") or 0)
        if not 0 < length <= 16 * 1024:
            self.send_json(400, {"ok": False, "error": "missing or oversized body"})
            return
        raw = self.rfile.read(length).decode("utf-8", "replace")
        query = {k: v[0] for k, v in parse_qs(url.query).items()}
        try:
            data = json.loads(raw) if raw.lstrip().startswith("{") else {"message": raw}
        except json.JSONDecodeError:
            data = {"message": raw}
        message = str(data.get("message", "")).strip()
        if not message:
            self.send_json(400, {"ok": False, "error": "empty message"})
            return
        try:
            announce_text(message, data.get("chime") or query.get("chime"),
                          data.get("targets") or query.get("targets", "all"),
                          data.get("outro") or query.get("outro"))
        except Exception as err:
            log.exception("text announcement failed")
            self.send_json(502, {"ok": False, "error": str(err)})
            return
        self.send_json(200, {"ok": True})


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    CHIMES.mkdir(parents=True, exist_ok=True)
    CLIPS.mkdir(parents=True, exist_ok=True)
    ensure_default_chime()
    threading.Thread(target=cleanup_loop, daemon=True).start()
    public = ThreadingHTTPServer(("127.0.0.1", PUBLIC_PORT), PublicHandler)
    threading.Thread(target=public.serve_forever, daemon=True).start()
    log.info("public clip server on 127.0.0.1:%d, private API on :%d", PUBLIC_PORT, PRIVATE_PORT)
    ThreadingHTTPServer(("0.0.0.0", PRIVATE_PORT), PrivateHandler).serve_forever()


if __name__ == "__main__":
    main()
