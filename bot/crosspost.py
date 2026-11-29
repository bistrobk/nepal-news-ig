"""Post the same reel to Facebook Reels and YouTube Shorts.

Each platform runs only if its secrets are set, so a missing one is skipped, not an error.

    FB_PAGE_ID, FB_PAGE_TOKEN                  Facebook Page linked to the Instagram account
    YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN   from bot/yt_auth.py

    python -m bot.crosspost media/explainer-<slug>.mp4 explainers/<slug>.txt [facebook,youtube]
"""
import json
import os
import re
import sys

import requests

from . import config

FB_PAGE_ID = os.environ.get("FB_PAGE_ID", "")
FB_PAGE_TOKEN = os.environ.get("FB_PAGE_TOKEN", "")  # never-expiring Page token
YT = {k: os.environ.get(f"YT_{k.upper()}", "") for k in ("client_id", "client_secret", "refresh_token")}


def _ok(r, who):
    if r.status_code >= 400:
        raise RuntimeError(f"{who} {r.status_code}: {r.text[:500]}")
    return r.json() if r.text else {}


# ---------- Facebook Reels ----------

def _page_token():
    """FB_PAGE_TOKEN if set; else ask for one with the IG token; else the IG token itself."""
    if FB_PAGE_TOKEN:
        return FB_PAGE_TOKEN
    r = requests.get(f"{config.IG_API}/{FB_PAGE_ID}",
                     params={"fields": "access_token", "access_token": config.IG_TOKEN}, timeout=30)
    return r.json().get("access_token") if r.ok else config.IG_TOKEN


def facebook(video_path, caption):
    tok = _page_token()
    url = f"{config.IG_API}/{FB_PAGE_ID}/video_reels"
    j = _ok(requests.post(url, data={"upload_phase": "start", "access_token": tok}, timeout=60), "FB start")
    vid = j["video_id"]
    size = os.path.getsize(video_path)
    with open(video_path, "rb") as f:
        _ok(requests.post(j["upload_url"], data=f, timeout=600, headers={
            "Authorization": f"OAuth {tok}", "offset": "0", "file_size": str(size)}), "FB upload")
    _ok(requests.post(url, data={"upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED",
                                 "description": caption, "access_token": tok}, timeout=60), "FB finish")
    return vid


# ---------- YouTube Shorts ----------

def _yt_access():
    j = _ok(requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": YT["client_id"], "client_secret": YT["client_secret"],
        "refresh_token": YT["refresh_token"], "grant_type": "refresh_token"}, timeout=30), "YT token")
    return j["access_token"]


def yt_meta(caption):
    lines = [l for l in caption.splitlines() if l.strip()]
    title = re.sub(r"[<>]", "", lines[0])
    title = (title[:90].rsplit(" ", 1)[0] if len(title) > 90 else title) + " #Shorts"
    tags = [t[1:] for t in re.findall(r"#\w+", caption)][:15]
    return {
        "snippet": {"title": title, "description": caption.replace("<", "").replace(">", "")[:4900],
                    "tags": tags, "categoryId": "27", "defaultLanguage": "en"},  # 27 = Education
        # the voice is AI-cloned, so declare it (YouTube's altered/synthetic content label)
        "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False,
                   "containsSyntheticMedia": True},
    }


def youtube(video_path, caption):
    tok = _yt_access()
    r = requests.post(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=UTF-8",
                 "X-Upload-Content-Type": "video/mp4",
                 "X-Upload-Content-Length": str(os.path.getsize(video_path))},
        data=json.dumps(yt_meta(caption)), timeout=60)
    _ok(r, "YT start")
    with open(video_path, "rb") as f:
        j = _ok(requests.put(r.headers["Location"], data=f, timeout=900,
                             headers={"Authorization": f"Bearer {tok}", "Content-Type": "video/mp4"}), "YT upload")
    return j["id"]


PLATFORMS = {
    "facebook": (lambda: bool(FB_PAGE_ID and (FB_PAGE_TOKEN or config.IG_TOKEN)), facebook),
    "youtube": (lambda: all(YT.values()), youtube),
}


def post_all(video_path, caption, only=None):
    """Returns {platform: id or 'error: ...'}. One failure never stops the others."""
    out = {}
    for name, (ready, fn) in PLATFORMS.items():
        if only is not None and name not in only:
            continue
        if not ready():
            print(f"{name}: no secrets, skipped")
            continue
        try:
            out[name] = str(fn(video_path, caption))
            print(f"{name}: posted {out[name]}")
        except Exception as e:
            out[name] = f"error: {e}"[:300]
            print(f"{name}: FAILED {e}")
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    only = a[2].split(",") if len(a) > 2 else None
    res = post_all(a[0], open(a[1]).read().strip(), only)
    print(json.dumps(res))
    sys.exit(1 if res and all(v.startswith("error") for v in res.values()) else 0)
