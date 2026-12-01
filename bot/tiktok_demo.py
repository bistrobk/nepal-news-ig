"""Local demo of the TikTok flow, for the app-review screen recording. Runs only on your Mac.

    .venv-tts/bin/python -m bot.tiktok_demo [slug]      (default slug: migration)

It asks for the app's Client key and Client secret (use the SANDBOX ones while recording;
typing is hidden), then opens http://localhost:8765. In the page:
  1. the finished reel and its caption,
  2. "Connect TikTok": the real TikTok login; the callback page shows a code, paste it back,
  3. the post screen: logged-in account, caption, and "Send to TikTok drafts",
  4. TikTok puts the video in your inbox; you finish it in the TikTok app.
Tokens stay in memory only and are gone when you stop the script (Ctrl+C).
"""
import getpass
import html
import json
import os
import secrets
import sys
import threading
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import requests

from .crosspost import TT_API, tiktok
from .tiktok_auth import REDIRECT, SCOPES

PORT = 8765
S = {"key": "", "secret": "", "state": "", "token": "", "user": {}, "job": "idle", "result": ""}
VIDEO = CAPTION = ""

CSS = """body{font:16px/1.5 -apple-system,system-ui,sans-serif;background:#f4f5f7;color:#111;margin:0}
main{max-width:860px;margin:32px auto;padding:0 20px}
header{display:flex;align-items:center;gap:12px;margin-bottom:20px}
header b{font-size:20px} header span{color:#666}
.card{background:#fff;border-radius:14px;padding:22px;box-shadow:0 1px 3px #0001;margin-bottom:18px}
.row{display:flex;gap:24px;flex-wrap:wrap} video{width:270px;border-radius:10px;background:#000}
.grow{flex:1;min-width:280px} textarea{width:100%;height:230px;font:14px/1.45 inherit;padding:10px;
border:1px solid #ccc;border-radius:8px;box-sizing:border-box}
button,.btn{background:#fe2c55;color:#fff;border:0;border-radius:8px;padding:11px 20px;font:600 15px inherit;
cursor:pointer;text-decoration:none;display:inline-block} button.alt{background:#eee;color:#111}
button:disabled{opacity:.5;cursor:default} input[type=text]{width:100%;padding:10px;font:14px monospace;
border:1px solid #ccc;border-radius:8px;box-sizing:border-box;margin:8px 0}
.acct{display:flex;align-items:center;gap:10px;margin-bottom:12px} .acct img{width:44px;height:44px;border-radius:50%}
.note{color:#555;font-size:14px} .ok{color:#0a7d33;font-weight:600} .err{color:#c00;font-weight:600}
ol{padding-left:20px;margin:6px 0}"""


def page(body):
    return f"""<!doctype html><meta charset="utf-8"><title>Sparsha reels uploader</title><style>{CSS}</style>
<main><header><b>Sparsha reels uploader</b><span>· posts my own videos to my own TikTok</span></header>{body}</main>"""


def reel_card(editable=False):
    cap = html.escape(CAPTION)
    box = (f'<textarea id="cap">{cap}</textarea>' if editable
           else f'<textarea readonly>{cap}</textarea>')
    return f"""<div class="card"><div class="row"><video src="/video" controls playsinline></video>
<div class="grow"><b>Caption</b>{box}<p class="note">{html.escape(os.path.basename(VIDEO))}</p></div></div></div>"""


def home():
    if S["token"]:
        return post_screen()
    return page(reel_card() + """<div class="card"><b>Step 1: connect your TikTok account</b>
<p class="note">Opens TikTok's own login. The app asks only for your basic profile (to show which account
is connected) and permission to upload a video to your TikTok drafts.</p>
<a class="btn" href="/login" target="_blank">Connect TikTok</a>
<form method="post" action="/code" style="margin-top:16px"><label class="note">After you allow access,
TikTok's page shows a one-time code. Paste it here:</label>
<input type="text" name="code" autocomplete="off" placeholder="paste code"><button>Continue</button></form></div>""")


def post_screen():
    u = S["user"]
    av = f'<img src="{html.escape(u.get("avatar_url", ""))}" alt="">' if u.get("avatar_url") else ""
    return page(f"""<div class="card"><div class="acct">{av}<div>Posting as <b>{html.escape(u.get("display_name", "?"))}</b>
<div class="note">Connected TikTok account</div></div></div></div>""" + reel_card(editable=True) +
                """<div class="card"><b>Step 2: send to TikTok</b>
<p class="note">The video goes to your TikTok inbox as a draft. Nothing is posted publicly by this tool.
In the TikTok app you open the notification, paste the caption, choose who can watch
(Everyone / Friends / Only you) and whether comments, Duet and Stitch are allowed, then tap Post.</p>
<button id="copy" class="alt" type="button">Copy caption</button>
<button id="send" type="button">Send to TikTok drafts</button>
<p id="st" class="note"></p><button id="out" class="alt" type="button">Disconnect</button></div>
<script>
const st=document.getElementById('st'), send=document.getElementById('send');
document.getElementById('copy').onclick=e=>{navigator.clipboard.writeText(document.getElementById('cap').value);e.target.textContent='Copied'};
document.getElementById('out').onclick=()=>fetch('/logout',{method:'POST'}).then(()=>location='/');
send.onclick=()=>{send.disabled=true;st.textContent='Uploading...';fetch('/send',{method:'POST'}).then(poll)};
function poll(){fetch('/status').then(r=>r.json()).then(j=>{
 if(j.job==='done'){st.innerHTML='<span class="ok">Sent. Check the TikTok app: it is in your inbox as a draft.</span>'}
 else if(j.job==='error'){st.innerHTML='<span class="err">'+j.result+'</span>';send.disabled=false}
 else{st.textContent='Uploading to TikTok... '+(j.result||'');setTimeout(poll,2000)}})}
</script>""")


def exchange(code):
    code = urllib.parse.unquote(code.strip().split("code=")[-1].split("&")[0])
    r = requests.post(f"{TT_API}/oauth/token/", data={
        "client_key": S["key"], "client_secret": S["secret"], "code": code,
        "grant_type": "authorization_code", "redirect_uri": REDIRECT},
        headers={"Content-Type": "application/x-www-form-urlencoded"}, timeout=30).json()
    if "access_token" not in r:
        raise RuntimeError(r.get("error_description") or r.get("error") or "no token")
    S["token"] = r["access_token"]
    u = requests.get(f"{TT_API}/user/info/?fields=open_id,display_name,avatar_url",
                     headers={"Authorization": f"Bearer {S['token']}"}, timeout=30).json()
    S["user"] = u.get("data", {}).get("user", {})


def upload():
    try:
        S["result"] = "sending file"
        tiktok(VIDEO, CAPTION, tok=S["token"])
        S["job"] = "done"
    except Exception as e:
        S["job"], S["result"] = "error", str(e)[:300]


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, body, ctype="text/html; charset=utf-8", code=200):
        b = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def go(self, where):
        self.send_response(303)
        self.send_header("Location", where)
        self.end_headers()

    def do_GET(self):
        p = self.path.split("?")[0]
        if p == "/":
            return self.send(home())
        if p == "/login":
            S["state"] = secrets.token_urlsafe(12)
            return self.go("https://www.tiktok.com/v2/auth/authorize/?" + urllib.parse.urlencode({
                "client_key": S["key"], "scope": SCOPES["draft"], "response_type": "code",
                "redirect_uri": REDIRECT, "state": S["state"]}))
        if p == "/status":
            return self.send(json.dumps({"job": S["job"], "result": S["result"]}), "application/json")
        if p == "/video":
            return self.video()
        self.send("not found", "text/plain", 404)

    def video(self):
        size = os.path.getsize(VIDEO)
        start, end = 0, size - 1
        rng = self.headers.get("Range", "")
        if rng.startswith("bytes="):
            a, _, b = rng[6:].partition("-")
            start = int(a or 0)
            end = min(int(b) if b else size - 1, size - 1)
        self.send_response(206 if rng else 200)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        if rng:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        with open(VIDEO, "rb") as f:
            f.seek(start)
            left = end - start + 1
            while left > 0:
                chunk = f.read(min(1 << 20, left))
                if not chunk:
                    break
                try:
                    self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    return
                left -= len(chunk)

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0) or 0)
        form = urllib.parse.parse_qs(self.rfile.read(n).decode())
        if self.path == "/code":
            try:
                exchange(form.get("code", [""])[0])
            except Exception as e:
                return self.send(page(f'<div class="card"><p class="err">Login failed: {html.escape(str(e))}</p>'
                                      '<a class="btn" href="/">Back</a></div>'))
            return self.go("/")
        if self.path == "/send":
            if S["job"] != "running":
                S["job"], S["result"] = "running", ""
                threading.Thread(target=upload, daemon=True).start()
            return self.send("{}", "application/json")
        if self.path == "/logout":
            S.update(token="", user={}, job="idle", result="")
            return self.send("{}", "application/json")
        self.send("not found", "text/plain", 404)


def main(slug="migration"):
    global VIDEO, CAPTION
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    VIDEO = os.path.join(root, "media", f"explainer-{slug}.mp4")
    CAPTION = open(os.path.join(root, "explainers", f"{slug}.txt")).read().strip()
    if not os.path.exists(VIDEO):
        sys.exit(f"No video at {VIDEO}")
    S["key"] = getpass.getpass("TikTok Client key, sandbox (hidden): ").strip()
    S["secret"] = getpass.getpass("TikTok Client secret, sandbox (hidden): ").strip()
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    print(f"Demo running at http://localhost:{PORT}  (Ctrl+C to stop)")
    webbrowser.open(f"http://localhost:{PORT}")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main(*(sys.argv[1:2] or ["migration"]))
