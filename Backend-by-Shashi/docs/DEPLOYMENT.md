# Deploying the Travel Verse API

How to run the backend for real users. Everything below needs accounts that only the project owner can create. Nothing here has been done yet.

The steps assume **Google Cloud Run**, because the app already uses Firebase, which runs on Google Cloud. Any host that runs a Docker container works the same way.

## 1. What you need first

| What | Where | Used for |
| --- | --- | --- |
| A Firebase project on the Blaze (pay-as-you-go) plan | Firebase console | Accounts, Firestore, Storage. Cloud Run and Storage need Blaze. |
| Email/Password sign-in turned on | Firebase console → Authentication → Sign-in method | Accounts |
| A Firestore database, in `asia-south1` (Mumbai) | Firebase console → Firestore | All data |
| A Storage bucket | Firebase console → Storage | Supplier photos, 360° photos, 3D models |
| Razorpay account, KYC done | dashboard.razorpay.com | Payments. Use test-mode keys until launch. |
| A domain for the API, such as `api.example.com` | Your registrar | `PUBLIC_BASE_URL` |
| Tax rates for room nights | The accountant | `ROOM_TAX_SLABS` |
| Cancellation policies and offers | The business | Hotel content and `/admin/offers` |
| Optional: a Sentry project | sentry.io | Error reports (`SENTRY_DSN`) |

## 2. Firebase setup

1. Deploy the rules and indexes from this folder. This needs `firebase login` once, as the project owner:
   ```bash
   firebase deploy --only firestore:rules,firestore:indexes,storage --project <project-id>
   ```
   The rules keep apps and browsers out of Firestore. Only the API reads and writes it. Storage allows public reads of `published/` only.
2. Create a service account for the API with these roles:
   - Cloud Datastore User;
   - Firebase Authentication Admin;
   - Storage Object Admin, on the bucket;
   - Service Account Token Creator, on itself. Signed links to private files need this.

   On Cloud Run, run the service as this account. No key file is needed. Never put a key file in the image or in git.

## 3. Settings

Set these as Cloud Run environment variables. Put the secret values in Secret Manager, not in plain variables. The server refuses to start in production if a required one is missing or a development-only one is on.

| Setting | Production value |
| --- | --- |
| `APP_ENV` | `production` |
| `PUBLIC_BASE_URL` | `https://api.example.com` |
| `ALLOWED_ORIGINS` | `[]` for a phone-only app; the web app's address if there is one |
| `DATA_STORE` | `firestore` |
| `AUTH_PROVIDER` | `firebase` |
| `FIREBASE_PROJECT_ID` | The project ID |
| `FIREBASE_WEB_API_KEY` | Project settings → General → Web API key (secret) |
| `DEMO_DATA` | `false` |
| `FILE_STORAGE` | `firebase` |
| `FIREBASE_STORAGE_BUCKET` | Such as `<project-id>.firebasestorage.app` |
| `PAYMENT_PROVIDER` | `razorpay` |
| `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET` | Razorpay → Account & Settings → API keys (secret) |
| `RAZORPAY_WEBHOOK_SECRET` | The secret you choose in step 5 (secret) |
| `ROOM_TAX_SLABS` | From the accountant, such as `[{"up_to_paise": 750000, "percent": 5}, {"percent": 18}]` |
| `RUN_JOBS` | `true` with one instance; see section 6 |
| `JOBS_TOKEN` | A long random value (secret), if a scheduler calls the jobs |
| `TRUSTED_PROXY_HOPS` | `1` on Cloud Run |
| `SENTRY_DSN` | Optional (secret) |
| `AI_PROVIDER`, `GEMINI_API_KEY` or `ANTHROPIC_API_KEY` | Optional; see the README |

## 4. Build and deploy

From `Backend-by-Shashi/`:

```bash
gcloud run deploy travel-verse-api \
  --source . \
  --region asia-south1 \
  --service-account <api-service-account-email> \
  --min-instances 1 --max-instances 1 \
  --concurrency 80 --memory 512Mi \
  --allow-unauthenticated
```

`--allow-unauthenticated` lets the app reach the API. The API checks logins itself.

Then map the domain: Cloud Run → Manage custom domains.

Keep **one instance** (`--max-instances 1`) at first, for two reasons:

- the per-IP limits and the login limits are kept in memory;
- the background jobs run inside the server.

Before scaling out, see section 6.

## 5. Razorpay webhook

In the Razorpay dashboard → Webhooks, add:

- **URL:** `https://api.example.com/api/v1/payments/webhook`
- **Secret:** a long random value. The same value goes in `RAZORPAY_WEBHOOK_SECRET`.
- **Events:** `payment.captured`, `payment.authorized`, `order.paid`, `refund.processed`, `refund.failed`.

Also set payments to **auto-capture** (Account & Settings → Payment capture).

## 6. Background jobs

Every minute, the jobs:

- release unpaid holds;
- pick up payments the app never confirmed;
- retry refunds.

Run them in one of two ways:

| Setup | How |
| --- | --- |
| One instance (start here) | `RUN_JOBS=true`. The server runs them itself. |
| Several instances | Set `RUN_JOBS=false`. Then create a Cloud Scheduler job that calls `POST https://api.example.com/api/v1/internal/jobs/run` every minute, with the header `X-Jobs-Token: <JOBS_TOKEN>`. |

The jobs are safe to run twice at the same time. Running them once a minute is still the plan.

Before going past one instance, also move the rate limits to a shared store, such as Redis on Memorystore. Today each instance counts on its own.

## 7. The first admin

1. Sign up in the app with the admin's email.
2. From a machine with the project's credentials, run:
   ```bash
   DATA_STORE=firestore AUTH_PROVIDER=firebase FIREBASE_PROJECT_ID=<id> FIREBASE_WEB_API_KEY=<key> \
     uv run python -m app.features.admin.make_admin admin@example.com
   ```
3. Then, through `/api/v1/admin/...`:
   - create the regions;
   - make managers;
   - add the offers.

## 8. Before opening to the public

Do these in order:

1. **Test payments end to end** with test-mode keys: book, pay, cancel and refund. Check that the webhook arrives in the Razorpay dashboard's webhook log.
2. **Check one uploaded photo.** Upload it, approve the hotel, and open its public link.
3. **Check that a 3D or 360° tour link works**, and stops working after 15 minutes.
4. **Switch Razorpay to live keys** and update the three secrets.
5. **Set up alerts:**
   - Cloud Monitoring, for 5xx responses and the instance count;
   - Sentry, for errors.
6. **Turn on Firestore backups:** daily, kept 7 days.
7. **Read [RUNBOOKS.md](RUNBOOKS.md)** so you know what to do when something breaks.
