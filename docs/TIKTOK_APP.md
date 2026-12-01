# TikTok developer app: application pack

You submit this yourself at developers.tiktok.com. Approval is not certain; small personal apps
are often rejected the first time. If it fails, the fallback is: the bot uploads each reel to your
TikTok **inbox as a draft** and you tap Post in the app (this needs a smaller review).

## Steps

1. Log in at developers.tiktok.com with the TikTok account that will post. Register as a developer.
2. Manage apps → Connect an app → type: **Individual / personal use**.
3. Fill the fields below. Add products: **Login Kit** and **Content Posting API**
   (turn on **Direct Post**). Scopes: `user.info.basic`, `video.publish`, `video.upload`.
   Login Kit > Web > Redirect URI: `https://bistrobk.github.io/nepal-news-ig/site/tiktok-callback.html`
   Then run `.venv-tts/bin/python -m bot.tiktok_auth draft` (or `direct` once Direct Post is approved).
4. URLs it asks for: website, privacy policy, terms of service. TikTok checks you own the site
   (a file or DNS record). The simplest free option is GitHub Pages on this repo; tell Claude if you
   want that set up. Draft pages are in `docs/site/`.
5. Upload the demo video (script below), then Submit for review.

## Field text (copy and edit)

**App name:** Reels Uploader (Nepal history)

**Description:**
A personal tool that posts my own short history videos about Nepal to my own TikTok account.
I make the videos myself (script, real archive photos with credits, my own voice). The tool only
uploads finished videos to the one account that logs in. It does not read, collect or store
anyone else's data.

**How the scopes are used:**
- `user.info.basic`: show which account is logged in before posting.
- `video.upload` / `video.publish`: upload my finished video and publish it with a caption,
  about two videos a week.

**Platform:** Web (runs as a scheduled job on GitHub Actions).

## Demo video script (1-2 min screen recording)

Uses the local demo page `bot/tiktok_demo.py` (draft / inbox flow, sandbox app).

Before recording, in the **Sandbox** tab: add Login Kit + Content Posting API, the same
redirect URI, and your TikTok account as a **target user**. Copy the sandbox Client key/secret.

1. Run `.venv-tts/bin/python -m bot.tiktok_demo migration`, type the sandbox key and secret (hidden).
2. Start recording (Cmd+Shift+5, record whole screen). The page shows the reel and caption.
3. Click **Connect TikTok**: log in on TikTok's page, show the scopes, press Allow.
4. Copy the code from the callback page, paste it in the demo page, press Continue.
5. Post screen: account name, caption, note about privacy/comments/duet/stitch. Press
   **Send to TikTok drafts** and wait for "Sent".
6. On your phone (mirror it, or record it too): open the TikTok inbox notification, paste the
   caption, show the privacy and comment/duet/stitch settings, tap Post.
7. Stop recording. Ctrl+C the script.

## What happens next

- Before approval, the API can only post as **private** ("Only me"). Same as YouTube.
- After approval, Claude adds `tiktok` to `bot/crosspost.py` and the `TIKTOK_*` secrets.
