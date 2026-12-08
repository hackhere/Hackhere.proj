# Runbooks

What to do when something goes wrong in production. Each runbook gives:

- the signs that something is wrong;
- what to check;
- how to fix it.

Setup is in [DEPLOYMENT.md](DEPLOYMENT.md).

**Finding a request.** Every response carries an `X-Request-ID` header, and every log line written while handling that request has the same `request_id`. Ask the guest or the app for it. Then filter the logs by it: Cloud Run → Logs, `jsonPayload.request_id="..."`.

**Finding a booking.** Guests quote the reference, such as `TV-RMB3Y2`. In the Firestore console, open `bookingRefs/TV-RMB3Y2`: its `booking_id` names the document in `bookings`.

**Running the jobs now.** The jobs release holds, pick up missed payments and retry refunds. They run every minute. To run them at once:

```bash
curl -X POST https://api.example.com/api/v1/internal/jobs/run -H "X-Jobs-Token: $JOBS_TOKEN"
```

The answer counts what they did.

## 1. Razorpay is down or slow

**Signs**

- Guests see "Payments are unavailable right now." That is `503 payments_unavailable`.
- Logs show `order_failed` or `verify_fetch_failed`.

**What happens on its own**

- Unpaid holds get one extra hour while Razorpay can't be reached, so guests mid-payment don't lose their rooms.
- Payments made meanwhile are picked up by the jobs once Razorpay answers again.

**Do**

1. Check https://status.razorpay.com.
2. If it will last more than a few minutes, pause new bookings, so guests aren't asked to pay when they can't:
   ```
   PUT /api/v1/admin/switches  {"bookingsPaused": true, "reason": "Razorpay outage"}
   ```
3. When Razorpay is back:
   - resume bookings (`"bookingsPaused": false`);
   - run the jobs now (see the top of this page).

## 2. A guest paid, but the booking isn't confirmed

**Check**

1. Find the booking.
   - `state: "confirmed"` means it is fine; the app may show old data.
   - `pending_payment` with an `order_id`: go on to step 2.
2. In the Razorpay dashboard, look up the order. Is there a captured payment?
3. Look at Razorpay → Webhooks → the delivery log. Did the webhook get a `200`?

**Do**

- Run the jobs now. They ask Razorpay about every unpaid booking with an order, and confirm the paid ones.
- If the rooms were taken in the meantime, the jobs refund the payment in full and send the guest a "Booking not completed" notification. That's expected.
- If the webhook keeps failing with `400`, `RAZORPAY_WEBHOOK_SECRET` doesn't match the dashboard. Set both to the same new value.

## 3. A refund is stuck or failed

**Signs**

- The booking shows `refund_state: "failed"`, or `"processing"` for more than 7 working days.
- Logs show `refund_failed` or `refund_rejected`.

**Do**

1. Run the jobs now. They retry `failed` refunds and check `processing` ones with Razorpay.
2. In the Razorpay dashboard, open the payment's refunds. A refund's receipt is `{bookingId}-refund`, and the backend never creates a second one with the same receipt. Never refund by hand while one is still processing.
3. If Razorpay says the refund can't be made (for example, the guest's card account is closed):
   - refund the guest another way;
   - record what you did and why in the booking's support notes, outside this system.

## 4. Errors are spiking (5xx)

**Check**

1. Look at Sentry, or the logs filtered by `severity>=ERROR`. Is it one endpoint or all of them?
2. Did it start with a deploy? Look at Cloud Run → Revisions.

**Do**

- **After a deploy,** roll back: Cloud Run → Revisions → the previous revision → Manage traffic → 100%.
- **Firestore errors** (`DeadlineExceeded`, `Unavailable`): check https://status.cloud.google.com. Search and hotel pages keep working from their cached copy. Bookings fail safely: nothing is half-written, because every booking change is one transaction.
- **Login errors:** check Firebase Authentication's status, and that `FIREBASE_WEB_API_KEY` is right.

## 5. Wrong or harmful hotel content is live

**Do**

- **A supplier's own mistake:** the supplier edits the hotel and sends it for review again. Prices and closed nights change at once from the rates calendar, with no review.
- **Urgent, such as illegal or abusive content:** suspend the supplier. This hides all its hotels from guests at once, and bookings already made stand:
  ```
  PUT /api/v1/admin/organisations/{orgId}/suspension  {"suspended": true, "reason": "..."}
  ```
- **A bad 360° photo or 3D model:** the supplier withdraws it (`DELETE /api/v1/supplier/tours/{id}`), or you suspend the supplier.

Every decision is in `GET /api/v1/admin/audit`.

## 6. A secret leaked

Rotate it at once, then redeploy. Secret Manager → new version → deploy a new revision.

| Secret | Where to rotate | Side effects |
| --- | --- | --- |
| `RAZORPAY_KEY_SECRET` | Razorpay → API keys → Regenerate | Checkouts already open fail; guests retry |
| `RAZORPAY_WEBHOOK_SECRET` | Razorpay → Webhooks → edit | Change both sides together |
| `JOBS_TOKEN` | Make a new random value | Update the Cloud Scheduler job too |
| A service-account key | Google Cloud → IAM → Service accounts → Keys → delete it | On Cloud Run there should be no key at all |
| `FIREBASE_WEB_API_KEY` | Restrict it (Google Cloud → APIs → Credentials) to the Identity Toolkit API | It isn't really secret, but keep it restricted |
| `SENTRY_DSN` | Sentry → Client keys → new key | None |

Afterwards, look at the audit log and Razorpay's activity for anything done with the old secret.

## 7. Nobody can get into the admin portal

Make an existing account an admin again from a trusted machine (see DEPLOYMENT.md, section 7):

```bash
uv run python -m app.features.admin.make_admin someone@example.com
```

The change is recorded in the audit log with the actor `cli`.

## 8. A user asks for their data to be deleted

The user can delete their account in the app's Settings (`DELETE /v1/me`).

- That's refused while they have a paid stay to come: cancel it first.
- Their wishlist and notifications are deleted.
- Past bookings are kept for tax records, without their name or account.

If they can't log in, do the same from the Firebase console. Delete the user in Authentication, then delete these in Firestore:

- `users/{uid}`;
- `staff/{uid}`, if present.

Also unlink their past bookings, as the app's own deletion does:

- set `uid` to `deleted_` followed by the first 16 characters of the SHA-256 hex digest of their uid;
- empty `guest_name`.

## 9. Data was deleted or corrupted

1. **Stop further damage.** If it is still happening:
   - pause bookings;
   - or scale Cloud Run to zero.
2. **Restore** from the daily backup into a **new** database: Firestore → Disaster recovery → Restore. Then compare it with the live one and copy back what's missing. Never restore over the live database while bookings continue.
3. **Run the jobs** once bookings resume.

## 10. Rooms look oversold

Rooms are taken inside a transaction that counts every night's booked and held rooms. Overselling isn't expected. If it seems to happen:

1. Open the room's nights: `hotels/{hotelId}/rooms/{roomId}/nights/{date}`. Note `booked`, `held` and `rooms`.
2. Count the paid bookings for that room and night.
3. A common cause is a supplier lowering `rooms` in the calendar. That is refused below what's booked, so check the audit log and the calendar for each night.

Then move or refund the extra guest, and report it as a bug with the request IDs.
