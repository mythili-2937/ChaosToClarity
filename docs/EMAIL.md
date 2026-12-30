# Account verification and recovery

## Test with F5

Open the project folder, install the current backend/requirements.txt in .venv, and press F5. Open http://127.0.0.1:8000/account.html. Local development with SMTP_HOST blank writes plain-text previews to uploads/mail-preview under the project. This folder is outside the static web root and excluded from Git and the Docker build. Anyone with filesystem access can read active links. Use this mode only with synthetic addresses on a private development machine. Do not share or commit previews.

1. Choose Create an account, enter a test email such as student@example.org and send the verification link.
2. In VS Code open the newest file containing -verify- under uploads/mail-preview. Ctrl+click its full URL. Keep the fragment after the #. Choose a username and enter your new password twice. This verifies your address and signs you in.
3. Sign out, choose Forgot password?, and submit the same address. Open the newest -reset- file. Follow the link and enter the new password twice. Sign in again. The earlier link and all sessions for that account should now fail.
4. Accounts created in the previous edition can still sign in. Select Verify a recovery email, request a link and open the -link- URL in the browser where you signed in. Confirm the current password. Recovery is unavailable until you complete this step.

For an existing SQLite installation, stop the old server, back up its uploads directory privately, and copy the full directory into the new project root before starting. Keep the same .env and UPLOAD_DIR. PostgreSQL users should keep the same DATABASE_URL. Two tables are created automatically. Do not run old and new versions concurrently during migration.

## Send real email

Set these values privately in .env on your PC or in the hosting service's secret editor. Never place credentials in frontend files, .env.example, chat, or source control.

```dotenv
SMTP_HOST=smtp.example.org
SMTP_PORT=587
SMTP_USER=your-provider-login
SMTP_PASSWORD=your-provider-smtp-secret
SMTP_FROM=accounts@example.org
PUBLIC_ORIGIN=https://your-app.example.org
```

Use your actual SMTP provider and authorized sender. Use a dedicated SMTP credential or app password. Port 587 requires STARTTLS and port 465 uses implicit TLS. TLS certificate verification is mandatory. Set the origin to the app address without a trailing slash. Local F5 may leave PUBLIC_ORIGIN blank to use http://127.0.0.1:8000 on that machine. Production requires an HTTPS origin and configured SMTP. Restart after changes.

Verify sender domain ownership, SPF, DKIM and DMARC. Disable click tracking or link rewriting for these transactional messages. Verify the host allows outbound SMTP and test inbox and spam-folder delivery before opening registration. Beware of hosting plans blocking SMTP ports. Messages are sent in a background task after the generic response. An accepted response does not prove delivery. There is no durable mail queue. Monitor delivery errors and provider bounces. Use Resend link if delivery fails.

## Security and limits

- No account or password exists for a pending registration. Registration requires possession of an email link. Existing accounts cannot have a recovery address replaced through this flow.
- Verification links last 30 minutes and reset links last 15 minutes. Only the newest link for the same address and purpose is usable. The app processes tokens on form submission. Opening the page alone does not consume a link.
- Tokens use 32 random bytes. Only SHA-256 digests persist in the database. Tokens travel in the URL fragment, which the account page clears, then in a POST body. Keep request-body logging off. Protect mailbox and local preview access.
- Successful resets atomically replace the salted scrypt verifier and revoke all account sessions. The user signs in again. The reset email includes the username.
- Requests are limited to 3 per address and 12 per client IP in each 15-minute window. Reset attempts are limited to 15 per client IP in that window. Eligible and ineligible addresses receive the same accepted response. An unavailable username can be changed before retrying registration.
- Expired tokens and local previews are periodically removed while the app is running. Use a private data directory. Treat old files and backups as sensitive.
