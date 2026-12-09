# Connecting YouTube Analytics for And Then What from the iPhone

Everything happens in Safari and Telegram on the iPhone. No Chromebook, no terminal, nothing to pay.

It reuses Minute Mayhem's sign-in:
- the same Google "Web application" client, which already lists the callback page;
- the same callback page on GitHub Pages: https://davidhagan3211-stack.github.io/survive-shorts/oauth/
- the same encrypted hand-over through ntfy.sh.

The permission is **read-only**: view your YouTube account and view YouTube Analytics reports. The upload login
(`YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`) is never changed. It is only read once, to learn which
channel is And Then What.

**Tip:** Google Cloud and GitHub hide some menus on phones. On their pages, tap **aA** in Safari's address bar,
then **Request Desktop Website**.

## A. Copy the Web client's ID and a new secret (Google Cloud, ~3 min)

1. Open https://console.cloud.google.com/auth/clients
2. At the top, make sure the project you made for Never Solved is selected. Minute Mayhem's client lives there.
3. Tap **Minute Mayhem studio**, the *Web application* client.
4. Copy the **Client ID** (copy icon). Paste it into Notes for a moment.
5. Tap **+ Add secret**, then copy the new **Client secret**.
   - Google shows it only once.
   - Don't disable or delete the old secret: Minute Mayhem uses it.
6. Check that the analytics API is on: open https://console.cloud.google.com/apis/library/youtubeanalytics.googleapis.com
   - It should say **Manage**. If it says **Enable**, tap it.
7. Check the app status: open https://console.cloud.google.com/auth/audience
   - It should say **In production**.
   - If it says **Testing**, tap **Publish app**. Otherwise Google ends the login after 7 days.

## B. Two GitHub secrets in the And Then What repository (Safari, ~2 min)

1. Open https://github.com/davidhagan3211-stack/town-story-engine/settings/secrets/actions/new
2. Add the Client ID:
   - **Name:** `ATW_ANALYTICS_CLIENT_ID`
   - **Secret:** paste the Client ID.
   - Tap **Add secret**.
3. Open the same link again and add the secret:
   - **Name:** `ATW_ANALYTICS_CLIENT_SECRET`
   - **Secret:** paste the Client secret.
   - Tap **Add secret**.
4. Delete the two values from Notes.
5. Tell Claude **"secrets added"**. Claude starts the sign-in run.

## C. Sign in (Telegram + Safari, ~1 min)

1. The And Then What bot sends **"📈 Connect YouTube Analytics"** with a **🔐 Sign in with Google** button.
   - The link works once, for 15 minutes.
2. Tap it and choose your Google account.
3. On **"Choose an account or brand account"**, pick **And Then What**.
   - Don't pick Minute Mayhem or Never Solved.
4. If you see **"Google hasn't verified this app"**:
   - tap **Advanced**;
   - then tap **Go to … (unsafe)**. It's your own app.
5. Tick **both** boxes, then tap **Continue**:
   - view your YouTube account;
   - view YouTube Analytics reports.
6. The page says **✅ Signed in**. Tap **Return to Telegram**.
7. Within a few seconds the bot shows the **channel name and channel ID**.
   - It checks that the channel is the same one the upload login belongs to.
   - It saves the login as the GitHub secret `ATW_ANALYTICS_REFRESH_TOKEN`.
   - It sends the first real retention report.

If you pick the wrong channel, nothing is saved. Ask Claude to start again.

## Security

- The sign-in code goes from Safari to the bot **encrypted**. It never appears in Telegram, a URL you share, the
  repository or a log.
- The code only works together with the run's one-time PKCE key and the client secret.
- The refresh token goes straight from the run's memory into the GitHub secret, through `gh secret set` on stdin.
  It is masked in the log and never printed.
- A wrong-channel login is discarded but not revoked, because revoking it could also cut Minute Mayhem's access
  through the same client.
- To remove the access: https://myaccount.google.com/connections (switch to the And Then What account).
