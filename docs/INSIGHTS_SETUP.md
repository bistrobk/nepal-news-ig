# Get real reach numbers (insights token)

The Monday scorecard reads stats with a separate secret, `IG_INSIGHTS_TOKEN`.
Posting keeps using `IG_ACCESS_TOKEN`, so a bad insights token can never stop posts.
If `IG_INSIGHTS_TOKEN` is empty, the bot falls back to `IG_ACCESS_TOKEN`.

Business Settings is not needed. The Sparsha Bot app already has `instagram_manage_insights`.

## Steps (about 5 minutes)

1. Open https://developers.facebook.com/tools/explorer/
2. Top right: Meta App = **Sparsha Bot**. User or Page = **Get User Access Token**.
3. Add these permissions: `instagram_basic`, `instagram_manage_insights`, `pages_show_list`,
   `pages_read_engagement`, `business_management`. Click **Generate Access Token** and allow
   the Sparsha Page and the Instagram account.
4. Click the blue (i) next to the token, then **Open in Access Token Tool**, then
   **Extend Access Token**. Copy the long token.
5. Back in the Explorer, paste the long token in the token box and run `GET me/accounts`.
   Copy the `access_token` of the Sparsha Page. This Page token does not expire.
6. GitHub repo > Settings > Secrets and variables > Actions > New secret:
   name `IG_INSIGHTS_TOKEN`, value = the Page token.
7. Test: Actions > weekly-report > Run workflow. The log should have no
   "insights error" lines, and state/report.md should show reach above 0.
