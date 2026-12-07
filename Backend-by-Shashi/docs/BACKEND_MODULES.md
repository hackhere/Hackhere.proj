# TravelVerse backend: module plan

Prepared 4 December 2026 and updated 7 December 2026 for API contract v0.3. This plan is for the real backend in `Backend-by-Shashi/`. **No module has started yet.**

The backend is split into 15 modules, M0 to M14, built one at a time. Each module is small enough to finish, test and review before the next one starts. For every module, this document covers:

- why it exists and what it delivers;
- the rules it must follow;
- where its code goes;
- how it will be tested;
- what has to happen before it can start.

The plan is based on:

| Source | What it settles |
| --- | --- |
| `Frontend-by-Gowdham/docs/API_CONTRACT.md` (v0.3) | What the Flutter app sends and expects back. **Where this plan and the contract differ, the contract wins** for anything the app reads or sends. |
| `Backend-by-Shashi/ARCHITECTURE.md` and the starter code | The folder layout and layer rules the code must follow. |

**What changed on 7 December** (after contract v0.3 and the new app screens):

- **Logins.** The app now logs in through the backend's own endpoints and doesn't include Firebase. The recommendation is therefore that the backend passes logins on to Firebase, so neither the app nor the contract has to change ([2.1](#21-how-people-log-in-blocks-m4)).
- **New module M6, account screens.** The bookings list, wishlist and notifications screens are built and need only a login, so their backend moves forward to M6.
- **Renumbering.** Hotel details, booking and payments move down one number each (M7, M8, M9).
- **Contract details now covered.** The `401 unauthorized` code, the CORS rules, `PATCH /v1/me` and `DELETE /v1/me` are all in this plan.

## Contents

1. [The plan at a glance](#1-the-plan-at-a-glance)
2. [Decisions needed before Phase 2](#2-decisions-needed-before-phase-2)
3. [How every module is built](#3-how-every-module-is-built)
4. [Phase 1: what the app needs now](#4-phase-1-what-the-app-needs-now)
5. [Phase 2: accounts and the account screens](#5-phase-2-accounts-and-the-account-screens)
6. [Phase 3: booking and money](#6-phase-3-booking-and-money)
7. [Phase 4: 3D, 360° and partners](#7-phase-4-3d-360-and-partners)
8. [Phase 5: launch](#8-phase-5-launch)
9. [Not in these 15 modules yet](#9-not-in-these-15-modules-yet)
10. [What to arrange outside the code](#10-what-to-arrange-outside-the-code)
11. [Glossary](#11-glossary)

## 1. The plan at a glance

Size is relative:

- **S**: a few endpoints, little stored data;
- **M**: more rules and more tests;
- **L**: concurrent changes, money or permissions, where mistakes are expensive.

| # | Module | Delivers | Needs first | Waiting on outside work | Size | Status |
| --- | --- | --- | --- | --- | --- | --- |
| M0 | Foundation | Error format, input checks, CORS, test setup, demo data layer | — | — | S | Not started |
| M1 | Homepage data | `GET /v1/destinations`, `GET /v1/offers` | M0 | — | S | Not started |
| M2 | Hotel search | `GET /v1/hotels/search` | M0 | — | M | Not started |
| M3 | AI chat | `POST /v1/chat` | M2 | An Anthropic API key, for Claude replies only | M | Not started |
| M4 | Accounts | Log in, sign up, password reset, edit profile, delete account | M0 | A Firebase project; the login approach confirmed ([2.1](#21-how-people-log-in-blocks-m4)) | M | Not started |
| M5 | Real database | Stored data behind the same code, demo data loader | M0–M2 | Database confirmed and installed ([2.2](#22-which-database-blocks-m5)) | L | Not started |
| M6 | Account screens | My bookings list, wishlist, notifications | M4, M5 | — | M | Not started |
| M7 | Hotel details | `GET /v1/hotels/{id}` with rooms | M2 | Contract section | M | Not started |
| M8 | Room booking | Quotes, room holds, bookings, cancellation | M4, M5, M7 | Contract section, cancellation policy | L | Not started |
| M9 | Payments | Razorpay orders, verification, webhooks, refunds | M8 | Razorpay test keys | L | Not started |
| M10 | Offers and coupons | Codes that work at checkout, live `/v1/offers` | M8, M9 | Real offers and their rules | M | Not started |
| M11 | 3D and 360° tours | Tour details and file links, loaded on demand | M5, M7 | Storage choice | M | Not started |
| M12 | Supplier portal | Hotels, rooms, prices, availability, uploads | M4, M5, M11 | Supplier screens designed | L | Not started |
| M13 | Admin and manager portal | Review queues, roles, stats, audit log | M4, M12 | Admin screens designed | L | Not started |
| M14 | Launch readiness | Hosting, automated checks, monitoring, backups | All shipped modules | Hosting account, domain | M | Not started |

- **Phase 1 (M0–M3) needs nothing from anyone else** and can be built and shown now.
- **After Phase 2 (M4–M6),** every screen in the app works against the real backend. Bookings will be empty because booking itself comes in Phase 3, and so will offers, which come in M10.

## 2. Decisions needed before Phase 2

### 2.1 How people log in (blocks M4)

- **The contract** (sections 5 and 6b) has the backend handle logins: `POST /v1/auth/login`, `/signup` and `/password-reset`, plus `PATCH /v1/me` and `DELETE /v1/me`. The app is already built this way and doesn't include Firebase.
- **The starter backend** says Firebase Authentication stores passwords and the backend never does. See `Backend-by-Shashi/app/features/authentication/README.md`.

| | A. Firebase in the app | B. Backend passes logins to Firebase (recommended) | C. Backend's own passwords |
| --- | --- | --- | --- |
| **How it works** | The app signs in with the Firebase SDK and sends Firebase's token on each call. | The app calls the contract's endpoints. The backend uses Firebase to create accounts, check passwords and send reset emails, then returns Firebase's token. | The backend stores password hashes and issues its own tokens. |
| **Who stores passwords** | Firebase | Firebase | Our database |
| **App and contract** | Login, sign-up and reset screens rebuilt around Firebase; contract section 5 rewritten | **No change** | No change |
| **Phone + password login** | Not offered by Firebase (its phone sign-in is a one-time SMS code) | The backend finds the account by phone number, then checks the password | Works |
| **Setting a new password** (contract section 9: "not built yet") | Firebase's own page | Firebase's own page, opened from the reset email | Has to be built |
| **Work and risk** | Least backend work, most app work | Medium backend work | Most work: password hashing, lockouts, reset links, email sending. It also breaks the rule in the starter's README. |

**Recommendation: B.** It keeps Gowdham's screens and the contract as they are, and passwords still never touch our database. There are two limits to agree with Gowdham:

1. **Reset by phone.** Firebase sends reset links by email only. When someone enters a phone number, the backend sends the link to that account's email. The app should then say "Check your email" instead of "Check your messages". Texting the link would need an SMS provider.
2. **Tokens last one hour.** Firebase's tokens expire after an hour (`expiresIn: 3600`). The v0.4 proposal adds refresh tokens, so the app can renew them without asking the user to log in again.

### 2.2 Which database (blocks M5)

Earlier planning chose **PostgreSQL on Supabase**, with Firebase kept only for logins. The starter, though, is still set up for **Firestore**: `firebase.json` emulators, `firebase/firestore.rules`, the collection list in `ARCHITECTURE.md`, and the Firestore client in `app/core/firebase.py`.

| | PostgreSQL (Supabase) | Firestore |
| --- | --- | --- |
| **Bookings without overselling** | Row locks and database constraints. This suits the booking design in M8. | Transactions are possible, with more limits. |
| **Search and filters** | Ordinary indexed queries, including "name contains…" | No "contains" text search. Matching on name or area needs a separate search index (Typesense is already a dependency). |
| **Running it locally** | Install PostgreSQL or Docker Desktop (neither is installed), or use a free Supabase project. | Java 21 for the emulator (not installed). |
| **Changes to the starter** | Add SQLAlchemy, a PostgreSQL driver and Alembic. Update the README and `ARCHITECTURE.md`. | None |

**Recommendation:** PostgreSQL, as earlier planning chose. Confirm it before M5. Phase 1 and M4 aren't affected either way, because Phase 1 code reads data through repositories that hide where the data lives, and M4 keeps accounts in Firebase.

### 2.3 Smaller points (settled; recorded so nobody trips on them)

- **Paths.** The contract uses `{baseUrl}/v1/...`, while the backend serves `/api/v1/...`. The app takes its base URL at build time, so Gowdham runs it with `--dart-define=API_BASE_URL=http://127.0.0.1:8000/api`. No code change is needed.
- **Error codes.**
  - The app reads the contract's lower-case codes with `field` and `retryAfter`, so the backend uses those:
    - `invalid_request`, `invalid_credentials`, `unauthorized`, `not_found`;
    - `email_taken`, `phone_taken`, `too_many_attempts`.
  - The starter's upper-case codes (`AUTH_REQUIRED`, `INVALID_TOKEN`) change to match.
  - Codes to propose for the next contract version: `forbidden` (logged in, but not allowed) and `server_error`.
- **Money.** The app gets whole rupees, as the contract says. The backend stores and calculates in paise as integers, and converts at the edge, so no floating-point money.
- **Field names.** JSON uses camelCase, through Pydantic aliases. Python code uses snake_case.

## 3. How every module is built

1. **Contract.** Read the matching section of `API_CONTRACT.md`. If there isn't one, draft it for Gowdham first. No endpoint is built before he has agreed to its shape.
2. **Build** in the feature's folder, following the layer rules in `Backend-by-Shashi/ARCHITECTURE.md`:
   1. `schemas.py`: request and response models, with camelCase aliases and input rules.
   2. `repository.py`: the only code that reads or writes stored data.
   3. `service.py`: the rules, such as availability, prices and permissions. It raises errors, not HTTP responses.
   4. `router.py`: turns HTTP into service calls, applies login and role checks, and returns the response models.
3. **Test** in `Backend-by-Shashi/tests/`. Every response is checked against the contract: field names, types, status codes and error codes.
4. **Try it** at http://127.0.0.1:8000/docs. From Phase 2 on, also try it in Gowdham's app, pointed at your backend.
5. **Review.** You read the changes and say "next". **Nothing is committed or pushed.**

**A module is done when:**

- its endpoints match the contract exactly;
- `uv run pytest`, `uv run ruff check .` and `uv run mypy app` all pass;
- you have tried it in `/docs`;
- `README.md` and `ARCHITECTURE.md` describe what now works;
- this document's status column is updated.

## 4. Phase 1: what the app needs now

### M0. Foundation

**Why:** every later module needs the same error format, test setup and way of reading data. Building them once stops each endpoint inventing its own.

**Delivers**

1. **The contract's error format on every error.** The body is always `{"error": {"code", "message", "field"?, "retryAfter"?}}`.

   | Situation | Today in the starter | After M0 |
   | --- | --- | --- |
   | Bad or missing parameter | `422` with FastAPI's `detail` list | `400 invalid_request`, `field` set to the parameter's name as the app sends it, for example `checkOut` |
   | Unknown path or ID | `404 {"detail": "Not Found"}` | `404 not_found` |
   | Missing or expired login token | `401` with `AUTH_REQUIRED` or `INVALID_TOKEN` inside `detail` | `401 unauthorized`. The app then logs the user out and asks them to log in again. |
   | Too many requests | (none yet) | `429 too_many_attempts` with `retryAfter` and a `Retry-After` header |
   | Unexpected crash | Starlette's plain `500` | `500 server_error` with a generic message. The details go to the logs only. |

2. **One error class for services**, such as `ApiError(status, code, message, field=None)`. Services raise it, and a single handler in `app/main.py` turns it into the response.
3. **CORS**, as contract section 1 requires for the web build:
   - answer `OPTIONS` preflight requests;
   - allow the methods `GET, POST, PUT, PATCH, DELETE` and the headers `Authorization, Content-Type, Accept`;
   - take origins from `ALLOWED_ORIGINS`, adding the port Gowdham runs Flutter web on (with `flutter run -d chrome --web-port 8080`, that is `http://localhost:8080`).

   Android and iOS builds don't use CORS.
4. **Settings and a clock.**
   - `PUBLIC_BASE_URL`, for building absolute image URLs.
   - A demo-data switch that refuses to turn on when `APP_ENV=production`.
   - A `today()` helper that returns the date in India (Asia/Kolkata), so date rules are correct and tests can fix the date.
5. **Demo catalogue.**
   - About five cities, each with a few hotels, room types, nightly prices and rooms per night, kept in a data file.
   - It is read through an in-memory repository with the same methods the database repository will have in M5.
   - Images are served from a `static/media` folder with absolute URLs. Record where each photo came from and its licence before anything outside local testing uses them.
6. **Test setup.** `tests/conftest.py` with FastAPI's `TestClient`, settings overrides and the fixed clock. Pytest is already configured in `pyproject.toml`.

**Files (proposed):**

- new: `app/core/errors.py`, `app/core/clock.py`, a demo data folder, `tests/conftest.py`, `tests/test_errors.py`;
- changed: `app/main.py`, `app/core/config.py`, `.env.example`.

**Tests**

- An unknown path returns the contract's `404` body.
- A bad parameter returns `400` with the right `field`.
- A crash returns `500 server_error` with no internals in the body.
- A CORS preflight for `PATCH` and `DELETE` from an allowed origin succeeds; one from any other origin is refused.

### M1. Homepage data

**Why:** the homepage is the first screen. It currently reads these lists from sample files in the app.

| Endpoint | Response | Rules |
| --- | --- | --- |
| `GET /v1/destinations` | `{"destinations": ["Bangalore", "Chennai", ...]}` | <ul><li>Cities with at least one hotel in the catalogue, so every suggestion leads to results.</li><li>Alphabetical, unless Gowdham wants another order.</li><li>Cached by the app for 5 minutes (`Cache-Control: max-age=300`).</li></ul> |
| `GET /v1/offers` | `{"offers": []}` | <ul><li>Empty until M10.</li><li>A code shown on the homepage must work at checkout, and there's no checkout yet.</li><li>The contract says an empty list hides the section, so the app needs no change.</li></ul> |

**Files:**

- `GET /destinations` goes in `features/location_preferences/`, whose router has no prefix.
- `GET /offers` goes in a new `features/offers/`, which M10 fills in later.

**Tests**

- Both endpoints return `200` in the contract's shape.
- Destinations are unique and not empty.
- After M2, every destination returns at least one hotel from search.
- Offers is an empty list.

### M2. Hotel search

**Why:** this is the core of the app. The search page calls it every time the user changes a filter.

**Request:** `GET /v1/hotels/search`

| Parameter | Rule | Error when broken |
| --- | --- | --- |
| `destination` | Optional. Trimmed, then matched as "contains", ignoring case, against city, area and hotel name. Empty means anywhere. | — |
| `checkIn` | Required, `YYYY-MM-DD`, today or later. "Today" is the date in India. | `400 invalid_request`, field `checkIn` |
| `checkOut` | Required, after `checkIn`, and at most 395 days from today | field `checkOut` |
| `rooms` | Required, 1 to 6 | field `rooms` |
| `guests` | Required, from `rooms` up to 12 | field `guests` |
| `maxPrice` | Optional, a positive whole number of rupees | field `maxPrice` |
| `minRating` | Optional, 0 to 5. The app sends 4.0 or 4.5. | field `minRating` |
| `amenities` | Optional, comma-separated: `wifi`, `pool`, `breakfast`, `spa`, `gym`, `parking`, `beachAccess`. An unknown value is an error. | field `amenities` |
| `sort` | `recommended` (default), `priceLow`, `priceHigh` or `rating` | field `sort` |

**How results are chosen**

1. **Nights.** Check-out is exclusive: a stay from the 5th to the 6th is one night.
2. **Availability.** A hotel qualifies when at least one room type has `rooms` units free on **every** night, and its room capacity × `rooms` is at least `guests`. A night with no inventory set means unavailable, never unlimited.
3. **Price.** `pricePerNight` is for the cheapest room type that qualifies: the average of its nightly prices over the stay, for one room, rounded to the rupee. The app multiplies by nights and rooms itself.
4. **Filters.** The price is no more than `maxPrice`, the rating is at least `minRating`, and the hotel has **all** the listed amenities.
5. **Order.**
   - `recommended` ranks by rating weighted by the number of reviews, so a 4.8 from 2,000 guests ranks above a 5.0 from three.
   - The other three sort orders are plain.
   - Ties are broken by hotel ID, so the order never jumps between calls.
6. **Limit.** At most 100 results. Paging waits for the contract's open question 7.
7. **No matches** is `200` with `{"hotels": []}`, not an error.

**Response:** `{"hotels": [Hotel, ...]}`.

- Each `Hotel` has `id`, `name`, `area`, `city`, `rating`, `reviewCount`, `pricePerNight`, `amenities` (in the app's display order) and `imageUrl` (absolute).
- Search results carry no 3D or 360° file links.

**Later, not in M2:** "Preferred location" ("near the airport") waits for the contract's open question 5. If it's agreed, it gets added to search using stored landmark coordinates. The distance is shown as straight-line distance, never as driving distance.

**Tests**

- Each parameter error returns the right `field`.
- Destination matching works on city, area and name, ignoring case.
- Each filter works on its own and combined.
- Each sort order is correct, and ties stay stable.
- A fully booked night removes a hotel.
- The price is averaged correctly when nightly prices differ.
- No matches returns an empty list.

### M3. AI chat

**Why:** the chat page helps users find hotels and plan within a budget. The app sends the whole conversation each time, so the backend stores nothing.

**Request rules**

- `messages` is not empty, and the last message is from the user.
- Roles are `user` or `assistant`.
- A user message is at most 2,000 characters.
- At most 50 messages per request. This limit is new; tell Gowdham.
- `hotelIds` appear only on assistant messages. Unknown IDs are ignored, not trusted.

**How a reply is made**

1. **With Claude.** When an Anthropic API key is set and the limits allow it:
   - Claude gets a `search_hotels` tool that calls the M2 service, and a `get_hotel` tool once M7 exists.
   - The model is set in settings. Measure the cost before choosing a large model for every message.
   - There are limits on tool calls (3 rounds), reply length and total time (about 20 seconds, inside the app's 30).
2. **Offline planner.** Used when there is no key, Claude fails, or Claude times out. It:
   - reads the city, budget ("under ₹5,000") and amenities ("beach", "pool") from the message;
   - runs a real search;
   - answers in simple sentences, without pretending to be the AI.
3. **Hotel cards.**
   - The backend builds `reply.hotels`, at most 3, from IDs the search actually returned.
   - A hotel name the model writes that isn't in the results never becomes a card.
   - Card prices are the usual nightly price, because chat has no dates (contract section 7.4).
4. **Text.** Plain text with line breaks kept. Markdown such as `**` or `#` is removed.

**Safety and cost**

- Hotel descriptions are treated as data, not instructions.
- The assistant has no booking, payment or account tools.
- Message text is not written to logs.
- Rate limit per device or IP address with `slowapi`, for example 10 a minute and 100 a day, returning `429 too_many_attempts` with `retryAfter`.
- Set a monthly spending limit in the Anthropic Console.
- Contract open question 4 asks whether chat needs login. If it does, the limits move to per user after M4.

**Files:**

- `features/ai_assistant/`. Its router prefix is `/ai` today, and the contract path is `/chat`, so the prefix changes.
- `app/integrations/ai/provider.py`.

**Tests**

- Request rule errors.
- The offline planner returns real hotel IDs.
- A fake Claude in tests (no network, no cost) exercises the tool loop and the rule that invented hotels are dropped.
- At most 3 cards.
- A timeout falls back to the offline planner.
- `429` returns `retryAfter`.

**Needs:** an Anthropic API key, for Claude replies only. Everything else works without it.

## 5. Phase 2: accounts and the account screens

### M4. Accounts

**Why:** the login, sign-up, forgot password and settings screens are built. Every 🔒 endpoint after this needs to know who is calling.

**Delivers (option B from [2.1](#21-how-people-log-in-blocks-m4))**

Firebase holds each account: email, password, name (as its display name) and phone number. M4 therefore doesn't need the database from M5.

| Endpoint | What the backend does | Answers |
| --- | --- | --- |
| `POST /v1/auth/signup` | <ul><li>Checks the contract's rules again: name not empty; valid email; phone of ten digits starting 6–9; password of at least 8 characters with a letter and a number.</li><li>Creates the Firebase account, then signs in.</li></ul> | <ul><li>`201` with `accessToken`, `expiresIn` and `user`</li><li>`409 email_taken` or `phone_taken`, with `field`</li><li>`400 invalid_request`</li></ul> |
| `POST /v1/auth/login` | <ul><li>With a phone number, finds that account's email first.</li><li>Checks the password through Firebase.</li></ul> | <ul><li>`200` with the same body as sign-up</li><li>`401 invalid_credentials`: the same answer for a wrong password and for no such account</li><li>`429 too_many_attempts` with `retryAfter`</li></ul> |
| `POST /v1/auth/password-reset` | <ul><li>Asks Firebase to email a reset link.</li><li>For a phone number, the link goes to that account's email.</li><li>Also used for "Change password" in Settings (contract 6b.2).</li></ul> | <ul><li>Always `202`, whether or not the account exists</li><li>`429 too_many_attempts`</li></ul> |
| `POST /v1/auth/refresh` (proposed in v0.4) | <ul><li>Swaps a refresh token for a new login token, through Firebase.</li><li>Login and sign-up also return `refreshToken`.</li></ul> | <ul><li>`200`</li><li>`401 unauthorized` when the refresh token was revoked by a password change or account deletion</li></ul> |
| `PATCH /v1/me` 🔒 | Updates the name and phone, with the same rules as sign-up. The email can't change here. | <ul><li>`200 {"user": {...}}`</li><li>`409 phone_taken`</li><li>`400`</li><li>`401 unauthorized`</li></ul> |
| `DELETE /v1/me` 🔒 | Deletes the Firebase account. Each later module adds its own clean-up here: the wishlist and notifications in M6, and keeping booking records as the law requires in M8. | <ul><li>`204`</li><li>`401 unauthorized`</li></ul> |

**Rules**

- **Token check.** Every 🔒 endpoint checks Firebase's token (already in `app/core/security.py`). A missing, expired or revoked token gets `401 unauthorized`.
- **Rate limits** on login, sign-up and reset, per account and per IP address.
- **Passwords** are never logged or stored by the backend.
- **Roles.** Everyone starts as `user`. `supplier`, `manager` and `admin` are granted only through M13, never by the app.
- **Fake Firebase for tests.** It lets tests run without the network, and it can never be switched on in production.
- **Reset emails and page (decided 7 December).** Use Firebase's default reset email and its own "new password" page for now. That needs no domain. A branded email and page come before launch (section 9).

**Files:**

- `features/authentication/`, for the three `/auth` endpoints;
- `features/user_profile/`, for `/me`;
- `app/integrations/firebase/auth.py`, for the calls to Firebase.

The current `GET /api/v1/users/me` isn't in the contract. Keep it as a check for developers, or remove it.

**Needs:**

- A Firebase project with email and password sign-in turned on. The free plan is enough.
- The project's Web API key in `.env`.
- Optionally, Java 21 to run Firebase's Auth emulator offline.

**Tests**

- Sign-up rule errors; `email_taken` and `phone_taken`.
- Login by email and by phone; the same `401` for a wrong password and for an unknown account.
- Password reset always answers `202`.
- Rate limits return `429`.
- Missing and expired tokens return `401 unauthorized`.
- `PATCH /v1/me` with a phone number another account uses gives `409`.
- After `DELETE /v1/me`, the old token no longer works.

### M5. Real database

**Why:** the in-memory catalogue disappears on restart and can't hold user data or bookings safely. Everything from M6 on needs stored data with transactions.

**Delivers (PostgreSQL route)**

1. **New dependencies:** SQLAlchemy 2, psycopg 3 (the PostgreSQL driver) and Alembic (schema migrations), added with `uv add`.
2. **Tables for what exists by then:**
   - users, linked to Firebase user IDs, and role grants;
   - regions and cities;
   - hotels and amenities;
   - room types and nightly rates;
   - **inventory days**: one row per room type per night, with the total, held and booked counts, and a database check that bookings never exceed the total.
3. **Repositories.** The M0–M2 repositories get a database version with the same methods. The in-memory version stays for fast unit tests; contract tests also run against PostgreSQL.
4. **Demo data loader.** A command that loads the demo catalogue. It can be run again safely, and it refuses to run in production.
5. **Migrations.** Reviewed by hand, and run as a separate step rather than on every server start.
6. **Documentation.**
   - Update `README.md`, `ARCHITECTURE.md` and `.env.example`.
   - Remove the Firestore setup only once nothing uses it.
   - Firebase Auth stays.

**Local setup:** install PostgreSQL, using the same major version Supabase runs, or install Docker Desktop. Alternatively, use a free Supabase project for development.

**If Firestore is chosen instead:**

- Install Java 21 for the emulator.
- Write Firestore repositories, with indexes in `firebase/firestore.indexes.json`.
- Plan a Typesense index for "contains" search on names and areas.

**Tests**

- All earlier contract tests pass against the database.
- The database rejects inventory going negative or over the total.
- The loader can be run twice with the same result.

### M6. Account screens: my bookings, wishlist, notifications

**Why:** these screens are built and run on sample data in the app (contract section 6a). They need only a login, not the booking flow. After M6, every screen except checkout talks to the real backend.

| Endpoint | What it does | Answers |
| --- | --- | --- |
| `GET /v1/bookings` 🔒 | <ul><li>The user's bookings, newest check-in first.</li><li>Until booking exists (M8) this is honestly an empty list.</li><li>The record and the list shape are built here; M8 adds the bookings.</li></ul> | `200 {"bookings": [...]}` |
| `GET /v1/wishlist` 🔒 | <ul><li>Saved hotels, most recently saved first, as `Hotel` objects.</li><li>`pricePerNight` is the usual price, since no dates are given.</li></ul> | `200 {"hotels": [...]}` |
| `PUT /v1/wishlist/{hotelId}` 🔒 | Saves a hotel. Saving it again is harmless. | <ul><li>`204`</li><li>`404 not_found` for an unknown hotel</li></ul> |
| `DELETE /v1/wishlist/{hotelId}` 🔒 | Removes a hotel. Removing it again is harmless. | <ul><li>`204`</li><li>`404 not_found` for an unknown hotel</li></ul> |
| `GET /v1/notifications` 🔒 | The user's notifications, newest first: `id`, `kind`, `title`, `body`, `createdAt` (UTC with time zone) and `read`. | `200 {"notifications": [...]}` |
| `POST /v1/notifications/{id}/read` 🔒 | Marks one notification as read. | `204` |
| `POST /v1/notifications/read-all` 🔒 | Marks all of them as read. | `204` |

**Rules**

- Every query is limited to the logged-in user. Another user's ID gives `404`, never their data.
- **Notifications come only from real events.** The `kind` values are:
  - `account`: a welcome message on sign-up;
  - `booking`: confirmed or cancelled (M8, M9);
  - `offer`: a new offer (M10);
  - `general`: anything else.

  No sample notifications are stored for real users.
- A saved hotel that is no longer published is left out of the list. It is never swapped for another hotel.
- `DELETE /v1/me` (M4) now also deletes the user's wishlist and notifications.

**Files:**

- `features/user_profile/`, for the wishlist;
- a new `features/notifications/`;
- `features/room_booking/`, for the bookings list.

**Tests**

- Without a token, every endpoint returns `401 unauthorized`.
- Saving a hotel twice keeps one entry; removing it twice is fine.
- An unknown hotel gives `404`.
- Lists are in the contract's order.
- Marking one or all notifications as read works.
- One user never sees another's data.
- Deleting an account removes its wishlist and notifications.

## 6. Phase 3: booking and money

Gowdham's contract leaves these screens out for now (section 9), so each module starts with a contract section drafted for him.

### M7. Hotel details

**Why:** "View hotel" on search results, chat cards, the wishlist and My bookings currently opens a placeholder. It is the only screen Gowdham is blocked on.

**Contract:** section 1 of the v0.4 proposal. Its fields replace the outline below once he agrees.

**Proposed endpoint:** `GET /v1/hotels/{id}`, optionally with `checkIn`, `checkOut`, `rooms` and `guests`.

- **Hotel fields:** `id`, `name`, `area`, `city`, `address`, a map location, `rating`, `reviewCount`, `description`, `photos[]`, `amenities`, check-in and check-out times, a short policy summary, and tour flags with a poster image (`has360`, `has3d`).
- **`rooms[]`:** `id`, `name`, `maxGuests`, `beds`, `photos`, `pricePerNight` for the dates, whether enough rooms are free, and whether it's refundable.
- **Without dates:** rooms show the usual price, and availability is left out.
- **Unknown or unpublished hotel:** `404 not_found`.

**Rules**

- Only published hotels are shown.
- Prices come from the same calculation as search, so the price on a search card always equals the price on the details page for the same dates.

**Tests**

- Price equals search for the same dates.
- An unknown ID gives `404`.
- A sold-out room shows as unavailable.
- Rooms that can't fit the guests are marked.

### M8. Room booking

**Why:** this is the step where the app takes a real reservation. It is the module where correctness matters most: a room must never be sold twice.

**Flow (proposed; the contract doesn't cover it yet)**

| Step | Endpoint | What happens |
| --- | --- | --- |
| 1. Quote | `POST /v1/quotes` with hotel, room type, dates, rooms and guests | <ul><li>Returns a `quoteId`, a nightly breakdown, the total, the cancellation policy and an expiry (for example 15 minutes).</li><li>Prices come only from the server.</li><li>A quote does **not** hold rooms.</li></ul> |
| 2. Book | `POST /v1/bookings` with `quoteId` and an `Idempotency-Key` header | <ul><li>Holds the rooms for every night in one transaction.</li><li>Creates the booking as `pending_payment` with a hold deadline.</li><li>Gives the booking a `reference` such as `TV-8K2Q4M`.</li></ul> |
| 3. Pay | M9 | <ul><li>Payment moves the booking to `confirmed` and adds a `booking` notification.</li><li>If the hold runs out first, a background job marks it `expired` and frees the rooms.</li></ul> |
| 4. View | `GET /v1/bookings` (built in M6), plus a proposed `GET /v1/bookings/{id}` | The owner only. |
| 5. Cancel | A cancellation preview, then `POST /v1/bookings/{id}/cancel` | <ul><li>The preview shows the penalty and the refund.</li><li>Cancelling frees the rooms.</li><li>The refund itself is handled in M9.</li><li>Contract 6a.1 says cancelling isn't in this version yet.</li></ul> |

**Statuses**

| Stored by the backend | Shown in the app's list (contract 6a.1) |
| --- | --- |
| `pending_payment` | Not listed (proposal to confirm with Gowdham) |
| `confirmed`, check-out still ahead | `upcoming` |
| `confirmed`, check-out passed | `completed` |
| `cancelled` | `cancelled` |
| `expired` | Not listed |

**Rules**

- **Frozen at booking:** the price and policy. A hotel changing its rates later doesn't change an existing booking. `totalPrice` in the list is what was paid, after any offer.
- **Retries:**
  - Sending the same request with the same `Idempotency-Key` returns the same booking.
  - A quote can be booked only once, even with a different key.
- **No overselling:** inventory rows are locked in a fixed order, and the database checks counts. This is tested with simultaneous requests for the last room, not one after the other.
- **Each change applied once:** each status change frees or confirms rooms exactly once, and writes a history entry.
- **The reference is shown, not trusted:** it is never accepted as proof of who owns a booking.
- **Deleting an account** (`DELETE /v1/me`) keeps booking records the law requires, unlinked from the deleted person.

**Needs from the business**

- A cancellation policy per hotel. No single rule fits every hotel.
- How GST applies to room prices, confirmed with an accountant rather than taken from old notes.

**Also:** the hold-expiry job in `app/workers/`, and adding `Idempotency-Key` to the CORS allowed headers.

**Tests**

- Concurrent last-room bookings: exactly one succeeds.
- Retries with the same key give the same booking; a reused key with a different request is refused.
- An expired quote is refused.
- Expiry frees rooms once.
- The list maps statuses as in the table above.
- A user can't see another user's booking.

### M9. Payments

**Why:** confirm bookings only when money has really been received, and handle refunds properly.

**Flow**

1. `POST /v1/payments/orders` creates a Razorpay order from the booking, with the amount calculated on the server.
2. The app opens Razorpay Checkout. Card and UPI details never touch our servers.
3. `POST /v1/payments/verify` receives the order ID, payment ID and signature. The backend:
   1. checks the signature;
   2. asks Razorpay for the payment's real status and amount;
   3. confirms the booking.
   Calling it twice still gives one confirmation.
4. `POST /v1/payments/webhook` receives Razorpay's notifications. The backend checks the signature on the raw body, stores each event once, then processes it, so a missed app callback still confirms the booking.
5. **Late payment.** If the payment arrives after the hold expired:
   - the backend holds the rooms again if they are still free;
   - otherwise it starts a refund automatically.
6. **Refunds.**
   - They go through the states requested, pending, then succeeded or failed.
   - The total refunded can never exceed what was paid.
   - The app is told whether the cancellation was accepted, the refund is processing, or the refund is done.
7. **Reconciliation.** A periodic job settles payments and refunds stuck in an unknown state.

**Mock gateway:** for local use and tests only. It refuses to run in production.

**Needs:**

- A Razorpay account. Test mode is free; live mode needs business KYC.
- A public URL for webhooks. During local testing, that means a tunnel.
- A contract section for the payment screens.

**Tests**

- A forged signature is refused.
- A wrong amount or order is refused.
- A duplicate webhook has no extra effect.
- Calling verify twice confirms once, with one notification.
- A late payment either re-holds the rooms or starts a refund.
- Two partial refunds can't exceed the payment.

### M10. Offers and coupons

**Why:** the homepage offers section stays hidden until codes actually work at checkout.

**Each offer stores:**

- what the app shows: code, title, benefit text, terms and image;
- when and where it applies: start and end dates, and eligible hotels or cities;
- how much it gives: minimum spend, and either a percentage or a fixed amount, with a maximum discount;
- how often it can be used: a limit per user and an overall limit.

At launch, one code applies per booking.

**How it works**

- The discount is applied in the quote (M8) and frozen into the booking.
- Uses are counted when the booking is confirmed. They are counted safely, so two simultaneous bookings can't exceed a limit.
- A code that doesn't apply returns a clear reason.
- `GET /v1/offers` then returns live offers only.
- A new offer can add an `offer` notification.
- Admins create offers in M13. Until then, a seed file.

**Needs from the business:**

- the real offers;
- who pays for each discount (the platform or the hotel);
- how discounts affect GST.

**Tests**

- An expired or ineligible code is refused with a reason.
- Limits hold under simultaneous bookings.
- The app can't send its own discount.

## 7. Phase 4: 3D, 360° and partners

### M11. 3D models and 360° tours

**Why:** let users look around a room before booking.

**Honest scope:**

- This module shows 360° photos and ready-made 3D models (GLB files) that suppliers upload.
- It does **not** scan rooms live.
- Turning a phone scan into a 3D model automatically is later work, once a real processing service is chosen and tested.

**Endpoints (proposed)**

| Endpoint | Returns |
| --- | --- |
| `GET /v1/hotels/{id}/tours` | Tours for the hotel: type (`panorama` or `model`), room type, title and poster image |
| `GET /v1/tours/{id}` | The file link, format, size and viewer hints (for example, the starting view angle). Fetched only when the viewer opens. |

**Rules**

- Only approved tours are returned.
- File links are short-lived when the storage is private.
- Search and details responses carry only the flags and the poster, never the large files.

**Storage decision (with M5):**

- Cloudflare R2 was the earlier plan.
- The starter has Firebase Storage set up.
- Use one of them, not both.

**Sample files:** a demo model that is not a scan of a real room must be labelled as a sample, never shown as the hotel's own room.

**Tests**

- Unapproved tours are hidden.
- File links expire.
- An unknown tour gives `404`.

### M12. Supplier portal

**Why:** hotels manage their own listings, prices, availability and tours. Suppliers use the same app as travellers and switch role.

**Delivers**

1. **Becoming a supplier.**
   - An application with business details and region.
   - A manager approves it (M13).
   - Approval creates a supplier organisation, which can have several staff members.
2. **Hotels.**
   - Created and edited as drafts. Changes go live after review.
   - The last approved version stays live in the meantime.
   - A hotel must be in a region the supplier is approved for.
3. **Rooms, prices and availability.**
   - Room types.
   - Prices by date range.
   - A calendar of rooms per night. It can't be reduced below rooms already held or booked.
   - Closed dates.
4. **Uploads.**
   - The backend creates an upload session and a short-lived upload link, and the app uploads the file.
   - The backend then checks the file's real type from its content (not its name), its size and dimensions, the 2:1 shape for 360° photos, and that a GLB file is valid.
   - Then review (M13), then a published version that can't be swapped afterwards.
5. **Bookings for their own hotels.** Guest name, dates, room and status. No payment details.
6. **Scoped to the organisation.** Every query is limited to the supplier's own organisation in the database query itself, not just by hiding buttons.

**Needs:**

- Supplier screens designed by Gowdham: in the app, or a web dashboard.
- Payouts and KYC are left out until there is a ledger and the legal setup (see section 9).

**Tests**

- Supplier A can't read or edit supplier B's hotel.
- Cutting rooms below existing bookings is refused.
- A file with the wrong content is refused.
- Edits don't touch the live version until approved.

### M13. Admin and manager portal

**Why:** someone has to approve suppliers, hotels and tours, and manage who has which role.

**Regional managers**

- Queues for supplier applications, role requests, hotel changes and tours, **only for their regions**.
- Approve or reject with a reason.
- A version check stops two reviewers overwriting each other.
- Nobody can approve their own submission.

**Admins**

- Search users. Grant and remove roles and regions.
- The last admin can't be removed. The first admin is created by a command on the server, never through the API.
- Manage offers (M10).
- Statistics per region, with clearly defined terms (bookings, payments received, refunds).
- Safety switches: pause new bookings, or suspend a supplier. These never stop refunds or access to existing bookings.

**Audit log:** every decision records who, what, the before and after, the reason and the time.

**Tests**

- A region X manager can't see the region Y queue.
- Self-approval is refused.
- Every decision writes an audit entry.
- Removing the last admin is refused.

## 8. Phase 5: launch

### M14. Launch readiness

**Why:** working code is not the same as a service people can rely on.

- **Hosting**
  - A container built from the existing `Dockerfile`, on a managed host near the database.
  - Separate development, staging and production setups.
  - Database migrations run as a release step.
- **Secrets**
  - Kept in the host's secret store, never in the repository.
  - Production refuses demo data, mock payments, the fake Firebase and emulators.
- **Monitoring**
  - Sentry (already a dependency) for errors.
  - Structured logs with a request ID (`structlog`).
  - Alerts for stuck payments, slow hold expiry and rising error rates.
- **Protection**
  - Rate limits on every public endpoint.
  - Request size limits.
- **Automated checks.** GitHub Actions runs `ruff`, `mypy` and `pytest`, with a PostgreSQL database, on every pull request.
- **Backups**
  - Daily database backups, plus a restore drill.
  - After a restore, payments are reconciled with Razorpay.
- **Load check** on search and booking before launch.
- **Runbooks** for when payments get stuck or a provider goes down.
- **Not code, but needed before taking real money:**
  - privacy policy, terms, and refund and cancellation policy (the app's Terms and Privacy pages are still placeholders);
  - DPDP Act compliance, including what account deletion keeps;
  - GST registration;
  - supplier agreements.

## 9. Not in these 15 modules yet

These are part of the wider product plan. Each becomes its own module when its turn comes.

- **Push and email notifications.**
  - The in-app list is in M6. Sending the same events by push (Firebase Cloud Messaging) or email is not planned yet.
  - A booking confirmation email is probably needed before launch, so it may be added alongside M9.
- **Branded password reset.** This needs your own domain:
  - reset emails sent from it;
  - your own "new password" page, or a screen in the app, instead of Firebase's;
  - a new `POST /v1/auth/password-reset/confirm` endpoint.

  Do it before launch, with the domain from M14.
- **A logout endpoint.** The v0.4 proposal has logout as the app deleting its tokens. "Log out of every device" would need an endpoint later.
- **Reviews and ratings** from real, completed stays. The demo ratings are not real reviews and must not be presented as such.
- **Support cases** linked to bookings.
- **Buses, flights, trains and packages.** Each needs a real provider agreement first.
- **Wallet, loyalty points and supplier payouts.** These need a proper ledger and legal setup first.
- **Automatic 3D from room scans.** This needs a chosen and tested processing service.

## 10. What to arrange outside the code

| What | For | Who | Notes |
| --- | --- | --- | --- |
| Confirm the login approach ([2.1](#21-how-people-log-in-blocks-m4)) | M4 | You, Gowdham, manager | Option B keeps the app and contract as they are. Agree the two limits in 2.1. |
| Create a Firebase project with email and password sign-in | M4 | You | Free plan. Put its Web API key in `.env`. |
| Confirm the database ([2.2](#22-which-database-blocks-m5)) | M5 | You, manager | Earlier planning chose PostgreSQL |
| Install PostgreSQL or Docker Desktop, or create a Supabase project | M5 | You | Not installed now |
| Install Java 21 | Optional for M4 (offline Auth emulator); M5 if Firestore | You | Not installed now |
| Anthropic API key with a spending limit | M3 | You or manager | Pay per use. The offline planner works without it. |
| Agree the v0.4 proposal (`API_CONTRACT_v0.4_PROPOSAL.md`) | M3, M4, M7 | Gowdham, with you | It answers open questions 1–8, adds hotel details and refresh tokens, and drafts booking and payment |
| Make booking, payment and cancellation final in the contract | M8, M9 | Gowdham, with you | Drafted in section 5 of the v0.4 proposal |
| Razorpay account in test mode | M9 | Manager | Live mode needs business KYC |
| Cancellation policy, offers, commission and GST rules | M8, M10, M12 | Manager | Business decisions, not code |
| Sample photos with known licences, and more demo hotels | M0, M5 | You | Every photo needs a recorded source and licence |
| Hosting account and domain | M14 | Manager | |

## 11. Glossary

| Term | Meaning |
| --- | --- |
| API contract | The written agreement on what the app sends and what the backend returns. |
| Endpoint | One URL and method the app calls, such as `GET /v1/hotels/search`. |
| 🔒 | An endpoint that needs the login token from `POST /v1/auth/login`. |
| Repository | The only code that reads or writes stored data. Swapping it changes where data lives without touching the rules. |
| Service | The code that holds the rules, such as prices, availability and permissions. |
| Hold | Rooms reserved for a short time while the user pays. They are freed if payment doesn't arrive. |
| Idempotency key | A unique value the app sends with a booking or payment request, so a retry after a network failure doesn't create a second booking. |
| Webhook | A call Razorpay makes to our backend to report a payment or refund, even if the app has closed. |
| Paise | One hundredth of a rupee. Money is stored as whole paise to avoid rounding errors. |
| Migration | A reviewed script that changes the database structure, run once per release. |
| CORS | Browser rules about which websites may call the API. Only the Flutter web build needs them. |
| Fake Firebase | A test-only stand-in for Firebase, so tests run without the network. Production refuses to start with it. |
