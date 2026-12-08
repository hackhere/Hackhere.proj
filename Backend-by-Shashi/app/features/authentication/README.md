# Accounts

The app never talks to Firebase. It sends sign-up, login, password-reset and refresh requests to this API (`/api/v1/auth/...`), and the backend passes them to the account store:

- **`AUTH_PROVIDER=firebase`**, used in production. `app/integrations/firebase/auth.py` uses:
  - the Admin SDK to create, find, update and delete accounts and to check login tokens;
  - Firebase's REST API to check passwords, refresh tokens and send reset emails.
- **`AUTH_PROVIDER=memory`**, the default while developing. Accounts are kept in the server's memory and lost on restart, and no emails are sent. The server refuses it when `APP_ENV=production`.

Rules:

- **Passwords.** Firebase stores and checks passwords. This API never stores or logs one; the memory store keeps only salted hashes.
- **Login tokens.** Every 🔒 endpoint gets the caller from `CurrentUser` in `app/core/security.py`. A missing, expired or revoked token answers `401 unauthorized`.
- **Roles** come from the account's `roles` custom claim. They're granted only by a trusted admin workflow, never by the app.
- **Rate limits** on login, sign-up, reset and refresh are in `service.py`, per IP address and per account.
