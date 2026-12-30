# Administrator guide

## Grant access to an existing verified account

Back up the current database before upgrading. Keep the same DATABASE_URL or the same private uploads directory for SQLite. On first launch the server adds tables for roles, limits, daily totals and the audit trail. No user is promoted automatically.

1. Start the app, open Account and create a verified account. In local preview mode the verification URL is in uploads/mail-preview. Existing accounts without email must add and verify an address first.
2. In VS Code select **Terminal → Run Task → Manage administrator access**. Select **grant** and enter the existing username. In the terminal type the verified email for that account. The task uses your project .venv and the database configured for this project.
3. Sign in again. In production, enable [two-factor authentication](SECURITY.md) under Account security. Then choose **Account → Admin dashboard**. The local dashboard is at http://127.0.0.1:8000/admin.html. The HTML shell is public. All account data and changes require administrator authorization on the server.
4. To remove privileges repeat the task and choose **revoke**. Both operations terminate the target's current sessions. Keep access to the trusted operator terminal for recovery.

Equivalent terminal commands from the project root, with the virtual environment active, are

```sh
python -m backend.manage_admin grant your_username
python -m backend.manage_admin revoke your_username
```

Run only the intended command. For a deployed site use a trusted shell connected to its PostgreSQL database. A grant made against local SQLite does not affect the hosted database. Verify the identity of the person behind the mailbox before granting privileges. Never publish a shared administrator password. Treat administrative access as sensitive and restrict access at your ingress where practical.

## Dashboard

- **Accounts** counts current members, including suspended members. **Signed in** counts distinct users with unexpired sessions. It does not indicate live browser connections.
- **Users** searches by username and displays up to 20 matches per page. The directory shows verification status and daily usage. It does not expose addresses, document names, file contents, profile answers, passwords or session tokens.
- **Manage** lets you suspend, reactivate or sign a user out everywhere. Suspension blocks subsequent sign-ins and invalidates sessions. Ongoing work may complete. Reactivation requires the user to sign in again. The dashboard cannot modify administrators, delete accounts, assign roles or change passwords. Users retain self-service deletion.
- **Edit limits** controls daily uploads and AI requests per account plus a shared daily AI ceiling. Setting a limit to zero blocks that activity. Defaults saved in the database take precedence over server settings until you choose **Restore environment settings**. Per-user overrides remain in effect until **Use defaults**. All users remain subject to the shared AI ceiling.
- **Reset usage** clears the selected user's two daily quota counters only. It does not erase history, replenish the shared AI budget or change security rate limits. Limits reset at midnight UTC. Existing cached analyses remain readable.
- **Usage trends** shows aggregate accepted upload attempts, reserved analyses, demo requests and registrations over 7, 30 or 90 UTC days including today. Select a category for the daily chart and expand daily counts for exact values. Retries inside a single AI request do not count separately. Failed attempts after reservation count. These are application events, not provider billing or confirmed successes.
- Historical tracking starts on upgrade. Days without tracked activity display zero, including earlier days. Today's pre-upgrade usage may still appear in quota counters. Daily totals survive account deletion. **Refresh** fetches a current snapshot. The latest 20 administrative changes show in the activity list. Audit records hold actor and target IDs and action details. The expiry sweep keeps 90 days of aggregate metrics and audit records.

## Release checks

Use two test accounts and grant only one admin rights. Confirm the regular user cannot load admin data. Set a custom upload limit of zero, check the upload is blocked and restore defaults. Suspend the test account and confirm sign-in fails until reactivation. Check that a user reset leaves site consumption unchanged. Review audit records and restore production limits before opening access. Run integration tests only against a disposable database because they change site-wide settings.

## Responding to a login lock

Review the 24-hour security totals and failed deliveries. Verify the member’s identity through a trusted channel before using Manage → Clear login lock. This audited action is limited to non-admin targets. It leaves suspension, passwords, second factors and independent traffic limits intact. A verified member receives a security notice.

See [audit verification and live monitoring](AUDIT.md) for dashboard controls and incident response.
