"""Post the same reel to Facebook Reels, YouTube Shorts and TikTok.

Each platform runs only if its secrets are set, so a missing one is skipped, not an error.

    FB_PAGE_ID, FB_PAGE_TOKEN                  Facebook Page linked to the Instagram account
    YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN   from bot/yt_auth.py
    TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET, TIKTOK_REFRESH_TOKEN   from bot/tiktok_auth.py
    TIKTOK_MODE   "draft" (default: lands in the TikTok inbox, you post it from the app)
                  or "direct" (posts straight away; needs the Direct Post review)

    python -m bot.crosspost media/explainer-<slug>.mp4 explainers/<slug>.txt [facebook,youtube]
"""
import json
import os
import re
import sys
import time

import requests

from . import config

FB_PAGE_ID = os.environ.get("FB_PAGE_ID", "")
FB_PAGE_TOKEN = os.environ.get("FB_PAGE_TOKEN", "")  # never-expiring Page token
YT = {k: os.environ.get(f"YT_{k.upper()}", "") for k in ("client_id", "client_secret", "refresh_token")}
TT = {k: os.environ.get(f"TIKTOK_{k.upper()}", "") for k in ("client_key", "client_secret", "refresh_token")}
TT_MODE = os.environ.get("TIKTOK_MODE", "draft")
TT_API = "https://open.tiktokapis.com/v2"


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


def yt_meta(caption, ai_voice=True, category="27"):
    lines = [l for l in caption.splitlines() if l.strip()]
    title = re.sub(r"[<>]", "", lines[0])
    title = (title[:90].rsplit(" ", 1)[0] if len(title) > 90 else title) + " #Shorts"
    tags = [t[1:] for t in re.findall(r"#\w+", caption)][:15]
    return {
        "snippet": {"title": title, "description": caption.replace("<", "").replace(">", "")[:4900],
                    "tags": tags, "categoryId": category, "defaultLanguage": "en"},  # 27 = Education, 25 = News
        # explainers: the voice is AI-cloned, so declare it (YouTube's altered/synthetic label)
        "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False,
                   "containsSyntheticMedia": ai_voice},
    }


def youtube(video_path, caption, **meta):
    tok = _yt_access()
    r = requests.post(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=UTF-8",
                 "X-Upload-Content-Type": "video/mp4",
                 "X-Upload-Content-Length": str(os.path.getsize(video_path))},
        data=json.dumps(yt_meta(caption, **meta)), timeout=60)
    _ok(r, "YT start")
    with open(video_path, "rb") as f:
        j = _ok(requests.put(r.headers["Location"], data=f, timeout=900,
                             headers={"Authorization": f"Bearer {tok}", "Content-Type": "video/mp4"}), "YT upload")
    return j["id"]


# ---------- TikTok ----------

def _tt_access():
    j = _ok(requests.post(f"{TT_API}/oauth/token/", data={
        "client_key": TT["client_key"], "client_secret": TT["client_secret"],
        "grant_type": "refresh_token", "refresh_token": TT["refresh_token"]},
        headers={"Content-Type": "application/x-www-form-urlencoded"}, timeout=30), "TT token")
    if "access_token" not in j:
        raise RuntimeError(f"TT token: {j.get('error_description') or j.get('error')}")
    return j["access_token"]


def _tt(tok, path, body, who):
    j = _ok(requests.post(f"{TT_API}{path}", json=body, timeout=60, headers={
        "Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=UTF-8"}), who)
    err = j.get("error", {})
    if err.get("code") not in (None, "ok"):
        raise RuntimeError(f"{who}: {err.get('code')} {err.get('message')}")
    return j.get("data", {})


def tiktok(video_path, caption, tok=None):
    tok = tok or _tt_access()
    size = os.path.getsize(video_path)
    # one chunk if the file is under 64 MB (TikTok's rule), else 10 MB chunks with the rest in the last one
    chunk = size if size <= 64_000_000 else 10_000_000
    n = max(1, size // chunk)
    source = {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": chunk, "total_chunk_count": n}
    if TT_MODE == "direct":
        creator = _tt(tok, "/post/publish/creator_info/query/", {}, "TT creator")
        privacy = os.environ.get("TIKTOK_PRIVACY", "SELF_ONLY")  # SELF_ONLY until the app is audited
        if privacy not in creator.get("privacy_level_options", []):
            raise RuntimeError(f"TT: privacy {privacy} not allowed, options {creator.get('privacy_level_options')}")
        title = caption.replace("<", "").replace(">", "")[:2200]
        data = _tt(tok, "/post/publish/video/init/", {"post_info": {
            "title": title, "privacy_level": privacy, "disable_comment": False,
            "disable_duet": False, "disable_stitch": False, "is_aigc": True}, "source_info": source}, "TT init")
    else:
        data = _tt(tok, "/post/publish/inbox/video/init/", {"source_info": source}, "TT init")
    with open(video_path, "rb") as f:
        for i in range(n):
            start = i * chunk
            end = size - 1 if i == n - 1 else start + chunk - 1
            f.seek(start)
            body = f.read(end - start + 1)
            r = requests.put(data["upload_url"], data=body, timeout=600, headers={
                "Content-Type": "video/mp4", "Content-Length": str(len(body)),
                "Content-Range": f"bytes {start}-{end}/{size}"})
            if r.status_code >= 400:
                raise RuntimeError(f"TT upload {r.status_code}: {r.text[:300]}")
    pid = data["publish_id"]
    for _ in range(60):  # up to ~5 min for TikTok to process
        st = _tt(tok, "/post/publish/status/fetch/", {"publish_id": pid}, "TT status")
        s = st.get("status", "")
        if s in ("PUBLISH_COMPLETE", "SEND_TO_USER_INBOX"):
            ids = st.get("publicaly_available_post_id") or []
            return ids[0] if ids else pid
        if s == "FAILED":
            raise RuntimeError(f"TT failed: {st.get('fail_reason')}")
        time.sleep(5)
    return pid  # still processing; TikTok finishes it on its side


PLATFORMS = {
    "facebook": (lambda: bool(FB_PAGE_ID and (FB_PAGE_TOKEN or config.IG_TOKEN)), facebook),
    "youtube": (lambda: all(YT.values()), youtube),
    "tiktok": (lambda: all(TT.values()), tiktok),
}


def post_all(video_path, caption, only=None, yt=None):
    """Returns {platform: id or 'error: ...'}. One failure never stops the others.
    `yt` = extra YouTube metadata, e.g. {"ai_voice": False, "category": "25"}."""
    out = {}
    for name, (ready, fn) in PLATFORMS.items():
        if only is not None and name not in only:
            continue
        if not ready():
            print(f"{name}: no secrets, skipped")
            continue
        try:
            out[name] = str(fn(video_path, caption, **(yt or {})) if name == "youtube" else fn(video_path, caption))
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
