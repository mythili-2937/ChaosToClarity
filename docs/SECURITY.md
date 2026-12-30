# Two-factor authentication and sign-in activity

## Enroll

1. Sign in and open **Account → Account security**.
2. Select **Set up authenticator** and confirm your current password. Open an authenticator such as Aegis, Google Authenticator, Microsoft Authenticator or another TOTP app.
3. Scan the QR code or enter the private setup key in the app. The QR image is generated locally on the server. It is never sent to a QR service. Keep your phone clock on automatic time.
4. Enter the six-digit code within ten minutes, then select **Enable 2FA**. The setup is tied to this session. Starting again invalidates the previous setup.
5. Save the ten recovery codes offline or in your password manager. The list is displayed once. Download creates a plaintext file, so store it securely and remove unprotected copies.
6. Sign out and sign in again. Enter your username and password first, then use a fresh six-digit code. A code used for setup or another action cannot be reused. Wait for the next 30-second interval if needed.

A recovery code can replace the authenticator code once. It does not replace the password. After signing in with a recovery code, check the remaining count. Replacing the set requires a current password and another unused code and invalidates the old set. If the phone was lost, use a second unused recovery code to turn off 2FA and enroll a new authenticator immediately. In production an administrator must first have their admin role revoked by a trusted operator before disabling 2FA. Grant the role again after enrollment.

Keep at least two unused codes available. A password reset preserves the enrolled factor and remaining codes. There is no email-only 2FA bypass. Losing both the authenticator and all recovery codes can lock you out. Never send passwords, QR screenshots, setup secrets, recovery codes or encryption keys to support.

## Monitor and respond

The security page lists unexpired sessions and events from the last 30 days in pages of 50. Events include registration, successful and denied sign-ins, failed second-factor verification, password changes and resets, factor changes and remote revocation. Unknown usernames, initial factor prompts and rate-limited attempts do not create entries. Browser/OS labels are inferred from untrusted user-agent strings. Only the approximate IPv4 /24 or IPv6 /48 network is stored in activity records. No geolocation lookup is performed.

End an unfamiliar session individually or sign out all other sessions. Sessions created before the upgrade may lack device details and can be cleared using **Sign out other sessions**. If compromise is suspected, also change your password and replace exposed codes. Password changes, enabling or disabling 2FA and replacing recovery codes end other sessions. Email password resets end all sessions. Reload the page to refresh the activity log. Admin sign-in counts are aggregates over 24 hours for existing accounts.

## Installation and secrets

The app adds security tables on startup. Back up the existing database before upgrading, stop older instances and use the same private data directory or PostgreSQL database. Existing users are initially unenrolled. The development F5 configuration generates a private Fernet key in uploads/.mfa-key on first setup if MFA_KEY is blank. Keep this file private and preserve it on upgrades. This convenience mode stores the key near the local database. For stronger separation use a secret manager from the first enrollment.

Production requires MFA_KEY and all replicas must use the same key. Generate a single Fernet key in a trusted private terminal with the virtual environment selected.

```powershell
.\.venv\Scripts\python.exe -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Save the result directly in your hosting platform's private secret settings. Never commit the value or include it in a ZIP. If migrating users who enrolled with a local key, configure the existing key instead of generating a different one. Back it up securely and separately from the database. Changing or losing this key makes existing encrypted authenticator seeds unreadable. There is no automatic key rotation. Test restoration before launch.

Production requires an enabled authenticator for administration. Regular account enrollment is voluntary. Account sign-in submissions are limited to 15 per username and 20 per network address per ten-minute window, including the second step. Sensitive account changes are limited to ten submissions per account in ten minutes. Keep clocks synchronized and configure trusted proxy addresses. TOTP can be phished. Consider phishing-resistant authentication for high-risk use.

## Login protection

The database tracks a rolling failure window per normalized username across workers. LOGIN_FAILURE_LIMIT defaults to 5, LOGIN_WINDOW_SECONDS to 600 and LOGIN_LOCK_SECONDS to 900. Wrong passwords and invalid second factors count. The initial request for a second factor is expected. A successful login clears failures. Blocked retries do not extend the lock. Independent username and network rate limits may still apply after unlock.

Existing sessions remain available for reviewing activity. Wait for expiry or complete a verified password reset, which clears the lock, ends sessions and keeps 2FA enabled. An authenticated password change also clears the lock. A third party who knows your username could trigger a temporary lock.

Successful logins are compared with up to 100 registration or successful login events in the past 30 days. A new browser or OS family, masked network or combination may trigger an alert. Recovery codes and success after three or more recent failures also trigger alerts. VPNs, roaming and browser changes can cause false positives. Similar devices on the same network may look identical. Review device and time before acting.

Verified addresses receive alerts for unusual sign-ins, locks, admin unlocks, password changes and resets, 2FA changes and replacement recovery codes. The database queue retries failed delivery up to five total attempts, with delays of 30, 60, 120 and 240 seconds. Pending messages expire after 24 hours. An interrupted delivery can result in a duplicate. Monitor the admin dashboard and check SMTP settings if deliveries fail. Local previews are sensitive. Restrict filesystem access and never publish the uploads directory.

## Trusted devices

Confirm your password and, when enabled, a fresh authenticator or recovery code. Up to ten browsers per account can be recognized for 30 days. A random HttpOnly SameSite Strict cookie is restricted to /api/v1 and marked Secure on HTTPS. The server stores its digest. Recognition requires the same account and browser/OS label. This is a browser profile identifier, not proof of physical device ownership. It grants no access and never suppresses alerts. Verified accounts get a notice when trust is added.

**Forget** removes recognition and ends linked sessions except your current one. Separate profiles, sessions created before approval and browsers with cleared cookies may be unlinked. Use **Sign out other sessions** if a device is lost. Password and factor changes, recovery code regeneration, password resets, administrator suspension and forced logout clear all trust. Ordinary logout preserves recognition.

## Session and audit policy

SESSION_IDLE_SECONDS defaults to 3600 (300–43200). Authenticated API requests count as activity, including background requests. The effective expiry shown is the earlier of inactivity expiry and the fixed 12-hour limit. SESSION_LIMIT defaults to 5 (1–50). A new sign-in ends the least recently active excess sessions. Existing sessions begin idle tracking on their first authenticated request after upgrade.

The account audit log includes trust, session and login changes. Search by event name. Save page as JSON downloads only the displayed results. Protect downloaded files. The history is database-backed and subject to account deletion and 30-day cleanup. It is not immutable. Expired sessions can be removed during cleanup without individual audit entries. Administrator actions also appear in the separate admin history.
