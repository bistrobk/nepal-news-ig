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

TikTok wants to see the whole flow, including their login screen and the post settings.

1. Show the reel file and its caption text (the finished video).
2. Run the tool. The TikTok login page opens; log in and allow the scopes.
3. Show the post screen the tool presents: account name, caption, privacy choice
   (Public / Friends / Only me), and allow comments / duet / stitch toggles. TikTok requires
   these choices to be shown to the user, not hidden.
4. Press Post. Show the video appearing on the TikTok profile.

Note: step 3 needs a small web page that Claude would build once you decide to apply.
Ask for it before you record.

## What happens next

- Before approval, the API can only post as **private** ("Only me"). Same as YouTube.
- After approval, Claude adds `tiktok` to `bot/crosspost.py` and the `TIKTOK_*` secrets.
