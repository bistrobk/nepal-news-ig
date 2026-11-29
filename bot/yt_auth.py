"""One-time YouTube login. Run on your own Mac, then never again (unless you revoke access).

    .venv-tts/bin/python -m bot.yt_auth ~/Downloads/client_secret_XXXX.json

It opens Google sign-in in your browser. You pick the channel and allow "upload videos".
The three values go straight into GitHub secrets (YT_CLIENT_ID, YT_CLIENT_SECRET,
YT_REFRESH_TOKEN) and are never printed or saved to a file.
"""
import base64
import hashlib
import http.server
import json
import secrets
import subprocess
import sys
import urllib.parse
import webbrowser

import requests

SCOPE = "https://www.googleapis.com/auth/youtube.upload"
PORT = 8765


def main(path):
    c = json.load(open(path))
    c = c.get("installed") or c.get("web") or c
    cid, csec = c["client_id"], c["client_secret"]
    redirect = f"http://127.0.0.1:{PORT}"
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state = secrets.token_urlsafe(16)
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": cid, "redirect_uri": redirect, "response_type": "code", "scope": SCOPE,
        "access_type": "offline", "prompt": "consent", "state": state,
        "code_challenge": challenge, "code_challenge_method": "S256"})
    got = {}

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(self.path).query))
            if q.get("state") == state:
                got.update(q)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"Done. You can close this tab.")

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", PORT), H)
    print("Opening Google sign-in in your browser...")
    webbrowser.open(url)
    while "code" not in got and "error" not in got:
        srv.handle_request()
    if "error" in got:
        sys.exit(f"Google said: {got['error']}")
    r = requests.post("https://oauth2.googleapis.com/token", data={
        "code": got["code"], "client_id": cid, "client_secret": csec, "redirect_uri": redirect,
        "grant_type": "authorization_code", "code_verifier": verifier}, timeout=30)
    tok = r.json()
    if "refresh_token" not in tok:
        sys.exit(f"No refresh token ({r.status_code}): {tok.get('error_description') or tok.get('error')}")
    for name, val in (("YT_CLIENT_ID", cid), ("YT_CLIENT_SECRET", csec), ("YT_REFRESH_TOKEN", tok["refresh_token"])):
        subprocess.run(["gh", "secret", "set", name], input=val.encode(), check=True)
    print("Saved 3 GitHub secrets: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN.")


if __name__ == "__main__":
    main(sys.argv[1])
