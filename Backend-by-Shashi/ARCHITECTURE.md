# Backend structure

How the Travel Verse backend is organised, and the rules every part follows. What each endpoint does is in the [README](README.md), and the app-facing details are in the contract proposals in `docs/`.

## Layers

1. **`app/api/v1/router.py`** mounts the feature routers under `/api/v1`.
2. **Each feature in `app/features/<name>/`** has the same files:
   - `router.py`: HTTP inputs, login and role checks, response models;
   - `schemas.py`: request and response models (Pydantic, camelCase on the wire);
   - `service.py`: the rules;
   - `repository.py`: stored data. Routers and services don't reach into storage another way.
3. **`app/core/`** holds what every feature shares:
   - `config.py`: settings;
   - `documents.py`: the document store;
   - `security.py`: login tokens;
   - `errors.py`: the error format;
   - `media.py`: file checks;
   - `observability.py`: logs, request IDs, limits;
   - `clock.py`: India dates.
4. **`app/integrations/`** is the only code that talks to outside services: Firebase (accounts, Firestore, Storage), Razorpay, and the AI providers. Each sits behind an interface with an in-memory or mock version, so the rules run, and are tested, without any account.
5. **`app/workers/jobs.py`** runs the background jobs: holds, missed payments, refunds.

The app never talks to Firebase or Razorpay's servers directly, except Razorpay Checkout for card entry. Sign-up, login and payments go through this API. Never trust a role, price, availability or payment result just because the app sent it.

## Features

| Feature | Folder | Notes |
| --- | --- | --- |
| Destinations, offers | `location_preferences/`, `offers/` | Offers apply at checkout; uses are counted in the booking transaction |
| Search, hotel details | `hotel_search/`, `hotel_details/` | One pricing function for both, so a card and the details page always agree |
| Tours | `tours/` | 360° photos and 3D models; files served through 15-minute links |
| Booking | `room_booking/` | Quotes, holds, the cancellation policy (`cancellation.py`) |
| Payments | `payments/` | Checkout, verify, webhook, refunds |
| Accounts | `authentication/`, `user_profile/` | Firebase, or memory while developing |
| Wishlist, notifications | `user_profile/`, `notifications/` | |
| AI chat | `ai_assistant/` + `integrations/ai/` | Gemini or Claude with read-only catalogue tools; offline rules as fallback |
| Staff | `staff/` | Roles, regions, organisations, the audit log, access checks |
| Supplier portal | `suppliers/` | Drafts, review, rates calendar, uploads |
| Admin portal | `admin/` | Review decisions and admin tools; `make_admin.py` for the first admin |

## The document store

All data goes through `Documents` (`core/documents.py`), which has two versions:

- **Firestore**, in `integrations/firebase/documents.py`;
- **memory**, for quick runs and tests.

The memory version follows Firestore's rules where they matter. In particular, a transaction must read everything before it writes anything. So the business rules are written once, and the same tests run on both versions.

**Records.** They are dataclasses, saved with `dump` and read with `load`.

**Money.** It is stored in paise as integers and sent to the app in whole rupees, except Razorpay's `amountPaise`.

**Dates and times.**

- Dates use ISO 8601.
- "Today" means today in India.
- Stored times are UTC, to the second.

**Indexes.** Every query filters or sorts on one field, so Firestore needs no composite index. The `nights` collection-group query needs the field override in `firebase/firestore.indexes.json`.

## Rules that keep data correct

- **Rooms are taken in a transaction.** It reads every night of the stay and refuses if `booked + held` would pass the rooms for sale. Search and details read a cached copy of the catalogue, refreshed every minute and at once after a change made through this API. Booking never trusts that copy.
- **Retries are safe.**
  - `POST /bookings` needs an `Idempotency-Key`.
  - Each payment and webhook event is recorded once.
  - Each refund has a fixed receipt, `{bookingId}-refund`, and is looked for before a new one is made.
  - The jobs are safe to run twice at the same time.
- **The cancellation policy is fixed when the guest books.** Later edits by the supplier don't change bookings already made.
- **Every portal edit and decision carries the version it was based on.** A stale one is `409 version_conflict`.
- **Decisions are audited.** A reviewer's decision, the change it makes and its audit entry are written in one transaction.
- **Nobody reviews their own organisation's work.**
- **Managers only see their own regions.**
- **Supplier data is scoped in code.** Every supplier query is limited to the caller's organisation, and anything else answers `404`.
- **Roles live in `staff/{uid}`, not in login tokens,** so removing a role counts on the next request.
- **Uploads are checked by their bytes.** The type the uploader claims isn't trusted. Approved files are copied to a permanent place, so a supplier can't change what was reviewed.
- **Deleting an account** keeps past bookings for tax records, but unlinks them from the person.

## Running more than one server

Three things are kept in each server's memory today:

- the rate limits;
- the catalogue cache;
- the in-process job loop.

The cache is fine on several servers. Before running more than one:

- move the limits to a shared store;
- turn `RUN_JOBS` off, and call `/internal/jobs/run` from a scheduler instead.

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).
