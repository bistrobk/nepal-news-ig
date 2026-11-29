# Cross-posting setup: Facebook Reels + YouTube Shorts

Do this once. After that, every reel posted with the `explainer.yml` action also goes to
Facebook and YouTube. A platform with no secrets is skipped, so Instagram keeps working.

## Facebook (about 10 min)

1. **Make or pick a Facebook Page** for the account (facebook.com/pages/create).
2. **Link it to Instagram:** Instagram app → Settings → Accounts Center → add the Facebook account,
   or Page → Settings → Linked accounts → Instagram.
3. **Get a user token:** developers.facebook.com/tools/explorer → app "Sparsha Bot" → add permissions
   `pages_show_list`, `pages_manage_posts`, `pages_read_engagement` → Generate Access Token → allow the Page.
4. **Make it long-lived:** developers.facebook.com/tools/debug/accesstoken → paste → Extend Access Token →
   copy the long token.
5. **Save the Page token and id** (prints nothing; the Page token from a long-lived user token does not expire):

       T=$(pbpaste | tr -d '[:space:]')
       curl -s "https://graph.facebook.com/v21.0/me/accounts?fields=id,name,access_token&access_token=$T" \
         | python3 -c 'import sys,json; p=[x for x in json.load(sys.stdin)["data"] if x["name"]=="Sparsha"][0]; print(p["access_token"])' \
         | gh secret set FB_PAGE_TOKEN
       (same, but print p["id"]) | gh secret set FB_PAGE_ID

   The Instagram token (`IG_ACCESS_TOKEN`) is not touched.

## YouTube (about 20 min)

1. **Make the channel:** youtube.com → profile → Create a channel. Use a brand account so it can have
   its own name.
2. **Google Cloud project:** console.cloud.google.com → New project ("reels-uploader").
3. **Turn on the API:** APIs & Services → Library → "YouTube Data API v3" → Enable.
4. **Consent screen:** APIs & Services → OAuth consent screen → External → app name, your email →
   scope `.../auth/youtube.upload` → then **Publish app** (status "In production").
   In "Testing" the login dies after 7 days.
5. **Client:** Credentials → Create credentials → OAuth client ID → **Desktop app** → Download JSON.
6. **Log in once** on this Mac (opens the browser, puts 3 secrets into GitHub, prints nothing secret):

       .venv-tts/bin/python -m bot.yt_auth ~/Downloads/client_secret_XXXX.json

   Google will warn "app not verified". Click Advanced → Go to reels-uploader. Pick the channel.
   Then delete the downloaded JSON.
7. **Apply for the API audit** (needed for public videos, see below):
   support.google.com/youtube/contact/yt_api_form → "YouTube API Services - Audit and Quota Extension".
   Say: one channel, own content only, about 2 uploads a week, uploads from a GitHub Action.

**Important:** until Google approves the audit, videos uploaded through the API are locked to
**private**. They upload fine but nobody can see them. After approval, new uploads go public.
The audit usually takes a few days to a few weeks.

## Check it works

    gh workflow run explainer.yml -f slug=migration -f platforms=facebook,youtube

This re-posts an old reel to Facebook and YouTube only (Instagram is not touched).
The run log shows `facebook: posted <id>` / `youtube: posted <id>` or the error.

## Notes

- YouTube title = first caption line + `#Shorts`. Category Education. Marked "altered or synthetic
  content" (the voice is cloned) and "not made for kids".
- Facebook gets the full caption. Turn on Facebook's AI label in Meta Business Suite if it is not
  added automatically.
- TikTok: see `docs/TIKTOK_APP.md`.
