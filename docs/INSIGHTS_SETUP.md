# Get real reach numbers (insights token)

The Monday scorecard and the reels hook experiment read stats with a separate secret, `IG_INSIGHTS_TOKEN`.
Posting keeps using `IG_ACCESS_TOKEN`, so a bad insights token can never stop posts.
If `IG_INSIGHTS_TOKEN` is empty, the bot falls back to `IG_ACCESS_TOKEN`.

**Status on 15 Dec 2026:** every read fails with code 190, "The session has been invalidated because the
user changed their password or Facebook has changed the session". The token is dead; make a new one (Part B to D).
Posting is not affected. The Monday report now says this on its first line.

**Status on 3 Dec 2026:** the saved token still fails with
`(#10) Application does not have permission for this action` (weekly-report run 47080660072).
That means the token was made without `instagram_manage_insights`, or the app has not added that
permission yet. Do Part A first, then Part B.

**Checked 3 Dec 2026:** Part A is already done. In the Instagram use case, `instagram_manage_insights`,
`instagram_basic`, `pages_show_list` and `pages_read_engagement` all show **Ready for testing**, and you are the
app's Administrator. So the problem is the saved token: it was made without that scope. Start at Part B.

## Part A: make sure the app has the permission (2 minutes)

1. Open https://developers.facebook.com/apps/ and click **Sparsha Bot**.
2. Left menu: **Use cases**. Open the Facebook Login / Instagram use case, then **Customize** (or **Permissions**).
3. Find `instagram_manage_insights`. If it shows **Add**, click it. Do the same for `instagram_basic`,
   `pages_show_list` and `pages_read_engagement`.
4. Left menu: **App roles > Roles**. Your Facebook account must be listed as **Admin**.
   The app can stay in Development mode, because admins can use every permission without App Review.

## Part B: make the token (about 5 minutes)

1. Open https://developers.facebook.com/tools/explorer/
2. Top right: Meta App = **Sparsha Bot**. User or Page = **Get User Access Token**.
3. Under Permissions, add `instagram_basic`, `instagram_manage_insights`, `pages_show_list`,
   `pages_read_engagement` and `business_management`.
   Click **Generate Access Token**. In the popup, choose **Edit previous settings** if it shows, and tick the
   **Sparsha** Page and the Instagram account. If you skip this, the token gets no insights.
4. Click the blue **(i)** next to the token, then **Open in Access Token Tool**, then **Extend Access Token**.
   Copy the long token. It starts with `EAA`.
5. Go back to the Explorer tab. Clear the **Access Token** box at the top, paste the long token there, and
   don't click Generate again, because that replaces it.
   In the query box, type `me/accounts?fields=name,access_token`, keep the method on **GET**, and click **Submit**.
   In the result, find `"name": "Sparsha"` and copy the `access_token` value just under it, without the
   quotes. This is the Page token. It does not expire.

## Part C: check the token before saving it (1 minute)

1. Open https://developers.facebook.com/tools/debug/accesstoken/, paste the Page token, and click **Debug**.
2. It must show **Type: Page**, **Expires: Never**, and `instagram_manage_insights` under **Scopes**.
   If that scope is missing, go back to Part A step 3, then Part B step 3.

## Part D: save it and test

1. GitHub repo > Settings > Secrets and variables > Actions. Click `IG_INSIGHTS_TOKEN` and choose **Update**
   (or **New secret** if it's not there). Paste the Page token.
2. Actions > weekly-report > **Run workflow**. The log should have no `insights error` lines, and
   state/report.md should show reach above 0.

## If it still fails

| Error in the log | What it means | Fix |
|---|---|---|
| `(#10) Application does not have permission` | the scope is missing from the token or the app | Part A step 3, then make a new token |
| `(#190) ... session has been invalidated` | Facebook cancelled the token (password change or security reset). Seen 15 Dec 2026 | make a new token: Part B, C, D |
| `(#190) ... expired` or `Session has expired` | a short user token was saved, not the Page token | Part B steps 4–5 |
| `(#100) ... does not exist` | a token for the wrong Page or account | in Part B step 3, tick Sparsha and the Instagram account |
| `(#200) ... permission` | you are not an admin of the app or the Page | Part A step 4 |

Note: the bot calls `graph.facebook.com`, so the permission is `instagram_manage_insights`.
`instagram_business_manage_insights` belongs to the other API, Instagram Login, and does not help here.
