# YouTube API audit form: answers to paste

Form: https://support.google.com/youtube/contact/yt_api_form
Pick: "I want to request an audit / quota extension" (API client is private uploads only today).

**Google Cloud project:** reels-uploader (project number: 137363418626)

**API client name:** Sparsha reels uploader

**Website:** https://bistrobk.github.io/nepal-news-ig/site/
**Privacy policy:** https://bistrobk.github.io/nepal-news-ig/site/privacy.html
**Terms:** https://bistrobk.github.io/nepal-news-ig/site/terms.html

**Which YouTube channel uses it:** Sparsha (@BoredOfBeingWise). Only my own channel.

**What does your API client do?**
It is a small script that runs in my own GitHub Actions workflow. When I approve a short explainer
video about Nepal (made by me, with my own voice), the script uploads it as a YouTube Short to my
own channel with a title, description and tags. It uses only `videos.insert` with the
`youtube.upload` scope. It does not read, change or delete other users' data, and it has no other
users. Each upload is checked and approved by me before it runs.

**How many uploads?** About 2-3 Shorts a week (one upload call each, about 1,600 quota units per
video). The default 10,000 units/day is enough; I only need uploads to be public, not more quota.

**Who uses it?** Only me, the channel owner. No public sign-in, no other accounts.

**Data storage:** The refresh token is kept as an encrypted GitHub Actions secret. No YouTube data
is stored apart from the video id in a post log in my repo.
