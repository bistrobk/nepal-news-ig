"""One-time TikTok login. Run on your own Mac, then again about once a year (the login lasts 365 days).

    .venv-tts/bin/python -m bot.tiktok_auth [draft|direct]

It asks for the app's Client key and Client secret (from developers.tiktok.com > your app;
typing is hidden), opens TikTok login in your browser, and after you allow access the
callback page shows a short code. Paste that code back here (also hidden).
The three values go straight into GitHub secrets (TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET,
TIKTOK_REFRESH_TOKEN) and are never printed or saved to a file.
"""
import getpass
import secrets
import subprocess
import sys
import urllib.parse
import webbrowser

import requests

REDIRECT = "https://bistrobk.github.io/nepal-news-ig/site/tiktok-callback.html"
SCOPES = {"draft": "user.info.basic,video.upload",
          "direct": "user.info.basic,video.upload,video.publish"}


def main(mode="draft"):
    key = getpass.getpass("TikTok Client key (hidden): ").strip()
    sec = getpass.getpass("TikTok Client secret (hidden): ").strip()
    state = secrets.token_urlsafe(12)
    url = "https://www.tiktok.com/v2/auth/authorize/?" + urllib.parse.urlencode({
        "client_key": key, "scope": SCOPES[mode], "response_type": "code",
        "redirect_uri": REDIRECT, "state": state})
    print("Opening TikTok login in your browser. Allow access, then copy the code the page shows.")
    webbrowser.open(url)
    code = getpass.getpass("Paste the code (hidden): ").strip()
    code = urllib.parse.unquote(code.split("code=")[-1].split("&")[0])
    r = requests.post("https://open.tiktokapis.com/v2/oauth/token/", data={
        "client_key": key, "client_secret": sec, "code": code,
        "grant_type": "authorization_code", "redirect_uri": REDIRECT},
        headers={"Content-Type": "application/x-www-form-urlencoded"}, timeout=30)
    tok = r.json()
    if "refresh_token" not in tok:
        sys.exit(f"No refresh token ({r.status_code}): {tok.get('error_description') or tok.get('error')}")
    granted = tok.get("scope", "")
    for name, val in (("TIKTOK_CLIENT_KEY", key), ("TIKTOK_CLIENT_SECRET", sec),
                      ("TIKTOK_REFRESH_TOKEN", tok["refresh_token"])):
        subprocess.run(["gh", "secret", "set", name], input=val.encode(), check=True)
    subprocess.run(["gh", "variable", "set", "TIKTOK_MODE", "--body", mode], check=True)
    print(f"Saved 3 GitHub secrets (TIKTOK_*) and TIKTOK_MODE={mode}. Scopes granted: {granted}")


if __name__ == "__main__":
    main(*(sys.argv[1:2] or ["draft"]))
