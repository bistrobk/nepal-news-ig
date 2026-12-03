"""Instagram Graph API (Facebook Login for Business): publish images and Reels, read insights."""
import os
import time

import requests

from . import config


def _params(**kw):
    return {"access_token": config.IG_TOKEN, **kw}


def _stat_params(**kw):
    return {"access_token": config.IG_INSIGHTS_TOKEN, **kw}


def _check(r):
    if r.status_code >= 400:
        raise RuntimeError(f"IG API {r.status_code}: {r.text[:500]}")
    return r.json()


def _wait(container_id, tries=40, delay=6):
    for _ in range(tries):
        j = _check(requests.get(f"{config.IG_API}/{container_id}",
                                params=_params(fields="status_code,status"), timeout=30))
        code = j.get("status_code")
        if code == "FINISHED":
            return
        if code in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"container {container_id} failed: {j}")
        time.sleep(delay)
    raise TimeoutError(f"container {container_id} not ready")


def _publish(container_id):
    j = _check(requests.post(f"{config.IG_API}/{config.IG_USER_ID}/media_publish",
                             data=_params(creation_id=container_id), timeout=60))
    return j["id"]


def post_carousel(image_urls, caption):
    """Carousel of up to 10 images: one child container each, then the parent."""
    kids = []
    for u in image_urls[:10]:
        j = _check(requests.post(f"{config.IG_API}/{config.IG_USER_ID}/media",
                                 data=_params(image_url=u, is_carousel_item="true"), timeout=60))
        _wait(j["id"], tries=20, delay=3)
        kids.append(j["id"])
    j = _check(requests.post(f"{config.IG_API}/{config.IG_USER_ID}/media",
                             data=_params(media_type="CAROUSEL", children=",".join(kids),
                                          caption=caption), timeout=60))
    _wait(j["id"], tries=30, delay=4)
    return _publish(j["id"])


def post_image(image_url, caption):
    j = _check(requests.post(f"{config.IG_API}/{config.IG_USER_ID}/media",
                             data=_params(image_url=image_url, caption=caption), timeout=60))
    _wait(j["id"], tries=20, delay=3)
    return _publish(j["id"])


def post_story(image_url):
    """Image Story (1080x1920). Stories take no caption."""
    j = _check(requests.post(f"{config.IG_API}/{config.IG_USER_ID}/media",
                             data=_params(image_url=image_url, media_type="STORIES"), timeout=60))
    _wait(j["id"], tries=20, delay=3)
    return _publish(j["id"])


def post_reel(video_path, caption, video_url=None, cover_url=None):
    """Resumable upload of the local file; falls back to a public video_url.
    `cover_url` (a public JPEG) becomes the grid thumbnail."""
    extra = {"cover_url": cover_url} if cover_url else {}
    try:
        j = _check(requests.post(f"{config.IG_API}/{config.IG_USER_ID}/media",
                                 data=_params(media_type="REELS", upload_type="resumable",
                                              caption=caption, share_to_feed="true", **extra), timeout=60))
        size = os.path.getsize(video_path)
        with open(video_path, "rb") as f:
            _check(requests.post(j["uri"], data=f, timeout=300, headers={
                "Authorization": f"OAuth {config.IG_TOKEN}",
                "offset": "0", "file_size": str(size)}))
        cid = j["id"]
    except Exception as e:
        if not video_url:
            raise
        print(f"resumable upload failed ({e}); trying video_url")
        j = _check(requests.post(f"{config.IG_API}/{config.IG_USER_ID}/media",
                                 data=_params(media_type="REELS", video_url=video_url,
                                              caption=caption, share_to_feed="true", **extra), timeout=60))
        cid = j["id"]
    _wait(cid)
    return _publish(cid)


POST_METRICS = ["reach", "views", "saved", "shares", "total_interactions"]
REEL_METRICS = ["ig_reels_avg_watch_time"]
_errors = []


def _value(d):
    v = (d.get("values") or [{}])[0].get("value")
    return v if v is not None else d.get("total_value", {}).get("value")


def _insights(media_id, metrics):
    """Try all metrics in one call; if that fails, try them one by one. Log the first errors."""
    url = f"{config.IG_API}/{media_id}/insights"
    r = requests.get(url, params=_stat_params(metric=",".join(metrics)), timeout=30)
    if r.ok:
        return {d["name"]: _value(d) for d in r.json().get("data", [])}
    out = {}
    for m in metrics:
        r = requests.get(url, params=_stat_params(metric=m), timeout=30)
        if r.ok:
            out.update({d["name"]: _value(d) for d in r.json().get("data", [])})
        elif len(_errors) < 5:
            _errors.append(f"{m}: {r.status_code} {r.text[:200]}")
            print("insights error", _errors[-1])
    return out


def recent_insights(limit=70):
    """Per-post numbers for the last ~week of posts. Failing metrics are logged and skipped."""
    j = _check(requests.get(f"{config.IG_API}/{config.IG_USER_ID}/media", params=_params(
        fields="id,caption,media_type,media_product_type,timestamp,permalink,like_count,comments_count",
        limit=limit), timeout=30))
    rows = []
    for m in j.get("data", []):
        metrics = POST_METRICS + (REEL_METRICS if m.get("media_product_type") == "REELS" else [])
        rows.append({**m, **_insights(m["id"], metrics)})
    return rows


def account_stats(days=7):
    """Followers now, plus account reach / profile views / engaged accounts over the last `days`."""
    out = _check(requests.get(f"{config.IG_API}/{config.IG_USER_ID}", params=_params(
        fields="followers_count,media_count"), timeout=30))
    until = int(time.time())
    for metric in ["reach", "profile_views", "accounts_engaged", "follows_and_unfollows"]:
        r = requests.get(f"{config.IG_API}/{config.IG_USER_ID}/insights", params=_stat_params(
            metric=metric, period="day", metric_type="total_value",
            since=until - days * 86400, until=until), timeout=30)
        if r.ok:
            for d in r.json().get("data", []):
                out[d["name"]] = _value(d)
        else:
            print("account insights error", metric, r.status_code, r.text[:200])
    return out
