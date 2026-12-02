# Turn on Instagram insights (reach, views, saves)

Right now the bot's token can post but can't read stats. The API returns error #10, so reach shows as 0 in the
Monday scorecard. To fix it, give the token one more permission. It takes about 5 minutes.

1. Open Meta Business Settings (business.facebook.com/settings), then go to **Users → System users**.
2. Pick the system user the bot uses and click **Generate new token**.
3. Choose the bot's app. Tick these permissions:
   - `instagram_basic`
   - `instagram_content_publish`
   - `instagram_manage_insights` (the new one)
   - `pages_show_list`
   - `pages_read_engagement`
   - `business_management`
4. Set the expiry to **Never** and click **Generate token**. Copy the token. It is only shown once.
5. In GitHub, go to the repo's **Settings → Secrets and variables → Actions**. Open `IG_ACCESS_TOKEN`, click
   **Update**, paste the new token and save.
6. Check that it worked: the next hourly post should still publish. Next Monday's scorecard should show real reach
   numbers instead of 0.

If a post fails after the change, the token was probably pasted wrong or a permission is missing. Make a new
token and try again.
