# Travel Verse backend

Shashi's Python 3.12 and FastAPI backend for the Travel Verse hotel app. It follows the API contract in `Frontend-by-Gowdham/docs/API_CONTRACT.md`. The work is planned module by module in [docs/BACKEND_MODULES.md](docs/BACKEND_MODULES.md), and the proposed additions to the contract are in [docs/API_CONTRACT_v0.4_PROPOSAL.md](docs/API_CONTRACT_v0.4_PROPOSAL.md) and [docs/API_CONTRACT_v0.5_PROPOSAL.md](docs/API_CONTRACT_v0.5_PROPOSAL.md). Deploying is in [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md), and what to do when something breaks is in [docs/RUNBOOKS.md](docs/RUNBOOKS.md).

## What works now

Paths are under `/api/v1`. 🔒 needs a login token. The full list, with schemas, is at `/docs` on a running server.

**For guests (the app):**

| Endpoints | Contract section | What they do |
| --- | --- | --- |
| `GET /destinations` | 3.1 | <ul><li>Cities with at least one listed hotel, alphabetically.</li><li>Cached for 5 minutes.</li></ul> |
| `GET /offers` | 3.2 | Live offers. Their codes work at checkout. |
| `GET /hotels/search` | 4 | Hotels with rooms free for every night of the stay. <ul><li>Filtered by destination, price, rating and amenities.</li><li>Sorted four ways.</li><li>Priced as the nightly average for one room.</li></ul> |
| `GET /hotels/{id}` | v0.4 proposal, section 1 | <ul><li>The details page, with `has360` and `has3d`.</li><li>With dates, rooms and guests, it adds prices and availability for that stay.</li></ul> |
| `GET /hotels/{id}/tours`, `GET /tours/{id}` | v0.5 proposal, section 5 | 360° photos and 3D rooms. A file link lasts 15 minutes. |
| `GET /hotels/{id}/rooms/{roomId}/layout` | v0.5, 9.1 | The floor plan: a room type's room numbers by floor, and which are free for a stay |
| `POST /hotels/{id}/ask` | v0.5, 9.2 | Questions about one hotel, answered from its details |
| `GET /hotels/{id}/reviews` | v0.5, 9.3 | The rating and the newest written reviews |
| `POST /quotes` 🔒 | v0.5, 1.1 | A price for a stay, with an optional offer code and room number. Valid for 15 minutes. |
| `POST /bookings` 🔒 | v0.5, 1.2 | Books a quote and holds the rooms for 15 minutes. Needs an `Idempotency-Key` header. |
| `GET /bookings`, `GET /bookings/{id}` 🔒 | 6a.1, v0.5 1.3 | My bookings, and one booking |
| `POST /bookings/{id}/payment`, `.../payment/verify` 🔒 | v0.5, 2 | Pay with Razorpay Checkout, then confirm |
| `GET /bookings/{id}/cancellation`, `POST .../cancel` 🔒 | v0.5, 3 | The refund a cancellation would give, then cancelling |
| `POST` and `GET /bookings/{id}/review` 🔒 | v0.5, 9.3 | Review a paid stay from its check-out day, once |
| `POST /chat` | 6, v0.5 6.5 | The AI chat. See [AI chat](#ai-chat). Signed in, chats are saved. |
| `GET /me/chats`, `GET` and `DELETE /me/chats/{id}` 🔒 | v0.5, 6.5 | Saved chats: list, open, delete |
| `POST /auth/signup`, `/login`, `/password-reset`, `/refresh` | 5, v0.4 4 | Accounts. See [Accounts](#accounts). |
| `GET`, `PATCH`, `DELETE /me` 🔒 | 6b | The logged-in user. Deleting is refused while a paid stay is to come. |
| `GET /wishlist`, `PUT` and `DELETE /wishlist/{id}` 🔒 | 6a.2 | Saved hotels |
| `GET /notifications`, `POST .../{id}/read`, `POST .../read-all` 🔒 | 6a.3 | Sign-up, booking, refund and review events |

**For hotel partners and staff:**

| Endpoints | What they do |
| --- | --- |
| `/supplier/...` 🔒 | The supplier portal. Apply, then manage hotels, which go live after review. Rates and availability change at once. Also uploads, 360° and 3D tours, and the bookings at the supplier's hotels. |
| `/admin/...` 🔒 | The manager and admin portal. Managers review in their own regions and see stats. Admins also manage staff access, regions, offers, the bookings switch and suppliers, hide reviews, and read the audit log. |

**For operations:**

| Endpoints | What they do |
| --- | --- |
| `POST /payments/webhook` | Razorpay's notifications |
| `POST /internal/jobs/run` | Runs the background jobs. Needs the `X-Jobs-Token` header. |
| `POST /dev/payments/{orderId}/pay` | Pays with the mock provider. Only while developing. |
| `GET /health` | Health check |

The details for the app are in [docs/API_CONTRACT_v0.5_PROPOSAL.md](docs/API_CONTRACT_v0.5_PROPOSAL.md).

Every error uses the contract's format: `{"error": {"code", "message", "field"?, "retryAfter"?}}`. Every 🔒 endpoint shows only what the caller may see. Another user's booking, or another supplier's hotel, is `404`.

### Bookings and payments

- **Holding rooms.** Booking holds the rooms for 15 minutes. Taking a room is one Firestore transaction over every night of the stay, so two guests can't both get the last room.
- **Paying.** `PAYMENT_PROVIDER=mock` (the default) moves no money. Debug builds pay through `/dev/payments/...`. `razorpay` needs the three Razorpay settings in `.env.example`.
- **Background jobs.** They run inside the server every minute (`RUN_JOBS`):
  - unpaid holds end;
  - payments the app never confirmed are picked up from Razorpay;
  - refunds are sent and checked.
- **Cancelling.** The policy is fixed when the guest books. Cancelling is free until a set number of hours before check-in. After that, a set number of nights is charged. Non-refundable rates refund nothing.
- **Taxes** come from `ROOM_TAX_SLABS`. The default is none until the accountant gives the rates.
- **Offer codes.** Their uses are counted inside the booking transaction, and given back when a booking expires unpaid.

### Files

Supplier uploads go straight to storage through a short-lived upload link. The backend then checks each file by its content:

| Kind | Format | Size and shape |
| --- | --- | --- |
| Photo | JPEG, PNG or WebP | Landscape, at least 1200 px wide, up to 10 MB |
| 360° photo | JPEG or PNG | Exactly 2:1, at least 2048 px wide, up to 30 MB |
| 3D model | GLB | Up to 50 MB |

Where files are kept is set by `FILE_STORAGE`:

- **`local`:** a folder on this computer, `var/storage`.
- **`firebase`:** the project's Storage bucket. Required in production.

When a hotel or tour is approved, its files are copied to a permanent place. Photos are public; tour files are served through 15-minute links.

### Staff and the first admin

- **Roles** are kept in Firestore (`staff/{uid}`) and read on every request, so a change counts at once.
- **The first admin** is made from the command line after they sign up:
  ```bash
  uv run python -m app.features.admin.make_admin someone@example.com
  ```
- **While developing,** `DEV_ADMIN_EMAILS` treats some accounts as admins. It's refused in production.

### Logs and limits

- **Log lines.** Each request is logged on one line, with a `request_id` that is also sent back in the `X-Request-ID` header. In production the logs are JSON for Cloud Logging. With `SENTRY_DSN` set, errors also go to Sentry.
- **Request limits.**
  - A body over 1 MB answers `413`.
  - More than 600 requests a minute from one IP address answers `429`.
  - Chat and login have their own, lower limits.

These limits are counted in memory, so run one server instance until they move to a shared store. See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Data

Hotels, wishlists, notifications and bookings are kept where `DATA_STORE` says:

| `DATA_STORE` | Where | Use it for |
| --- | --- | --- |
| `memory` (default) | Hotels from `app/demo/catalogue.json`; everything else in the server's memory, lost on restart. | Quick runs and most tests. |
| `firestore` | Firestore: your Firebase project, or the local emulator when `FIRESTORE_EMULATOR_HOST` is set. | Everything real. Required in production. |

Firestore holds:

- **Hotels:** `hotels/{id}`, with `rooms/{id}` under each hotel, and `nights/{date}` under each room for nights that differ from normal (booked, held, closed or repriced).
- **Bookings and quotes:** `bookings/{id}` and `quotes/{id}`, plus `idempotency/{hash}` and `bookingRefs/{reference}` to keep retries and references unique.
- **Payments:** `payments/{id}` and `paymentEvents/{id}`, to handle each payment and webhook once.
- **Offers:** `offers/{code}`, with `uses/{uid}`.
- **Each user's data:** `users/{uid}/wishlist/{hotelId}` and `users/{uid}/notifications/{id}`.
- **The portals:** `staff/{uid}`, `regions/{id}`, `organisations/{id}`, `supplierApplications/{id}`, `hotelDrafts/{id}`, `uploads/{id}` and `tours/{id}`.
- **Admin:** `auditLog/{id}` and `settings/switches`.

Only this API reads and writes it; `firebase/firestore.rules` keeps apps and browsers out. Search and hotel pages read a copy of the hotels, refreshed every minute and at once after a change made through this API. Booking always reads Firestore itself.

**Demo data.** `DEMO_DATA=true` (the default) serves the demo pictures and allows loading the demo data into Firestore. It contains:

- 15 made-up hotels, three in each of Bangalore, Chennai, Coimbatore, Goa and Hyderabad;
- generated gradient pictures, served at `/media/demo/...` (no real or licensed photos);
- two sample offers;
- four regions;
- 41 tours: 13 different 360° photos and 2 different 3D rooms, 2 to 4 per hotel. They are real CC0 photos and furniture from Poly Haven, but not of these hotels, so they're labelled as samples. The files are in `app/demo/tours/`, with their credits.

To load it:

```bash
uv run python -m app.demo.load_firestore   # safe to run again; refused in production
```

The tour files are already in the repository. To rebuild them, for example after changing which photos or furniture are used in `app/demo/tour_scenes.py` or the script, run the command below. It downloads from Poly Haven and caches in `var/cache/`. The 3D room posters briefly open a window to render.

```bash
uv run scripts/build_demo_tours.py
```

### Running everything locally on Firebase's emulators

No Firebase project needed. The emulators need Java; Android Studio's bundled Java works:

```bash
# Terminal 1 (Git Bash): Firestore on 8081, Auth on 9099, and a web UI on 4000
export JAVA_HOME="/c/Program Files/Android/Android Studio/jbr" PATH="/c/Program Files/Android/Android Studio/jbr/bin:$PATH"
firebase emulators:start --only firestore,auth --project demo-travel-verse
```

Then in `.env`:

```
DATA_STORE=firestore
AUTH_PROVIDER=firebase
FIREBASE_WEB_API_KEY=emulator
FIREBASE_PROJECT_ID=demo-travel-verse
FIRESTORE_EMULATOR_HOST=127.0.0.1:8081
FIREBASE_AUTH_EMULATOR_HOST=127.0.0.1:9099
```

Load the demo hotels once per emulator start (`uv run python -m app.demo.load_firestore`), then start the server. Accounts and data are visible at http://127.0.0.1:4000, and they're lost when the emulators stop.

## Accounts

The app sends sign-up, login and reset requests to this API, and the backend passes them to the account store set by `AUTH_PROVIDER`:

| `AUTH_PROVIDER` | Where accounts live | Use it for |
| --- | --- | --- |
| `memory` (default) | In the server's memory. Lost on every restart; reset emails aren't sent. | Trying the app before Firebase is connected. Refused in production. |
| `firebase` | Your Firebase project. Firebase stores and checks passwords and sends reset emails. | Everything real. |

**Connecting Firebase:**

1. In the Firebase console, create a project, open **Authentication → Sign-in method** and turn on **Email/Password**.
2. **Project settings → General:** copy the **Web API key**.
3. **Project settings → Service accounts → Generate new private key:** save the file in this folder under the name Firebase gives it (`...-firebase-adminsdk-....json`). Git ignores that name; never commit it.
4. In `.env`, set:
   ```
   AUTH_PROVIDER=firebase
   FIREBASE_WEB_API_KEY=<the Web API key>
   FIREBASE_CREDENTIALS_FILE=<the key file's name>
   ```
5. Restart the server.

Phone numbers are stored in Firebase as `+91` and the ten digits. Logging in by phone looks up that account's email, then checks the password. Reset links always go to the account's email, using Firebase's own email and page for now.

## AI chat

Chat answers in one of three ways, set by `AI_PROVIDER` in `.env`:

| `AI_PROVIDER` | Who answers | Cost |
| --- | --- | --- |
| `offline` (default) | Simple rules pick out a city, a budget, a minimum rating and must-haves (pool, beach, spa and so on), run the normal search and list up to three hotels. | Free, no account |
| `gemini` | Google's Gemini (`AI_MODEL`, default `gemini-3.5-flash-lite`). | Free tier with a daily limit for the whole app; paid after that |
| `claude` | Anthropic's Claude (`AI_MODEL`, default `claude-opus-5-5`). | Paid per message |

With either AI, the chat is a trip planner. It recommends the hotels that fit a trip and says why, plans trips day by day, answers questions about stays, and gives the full picture of a hotel the guest picks. It reads our data through five read-only tools: search, hotel details, guest reviews, live offers, and the price of a whole stay (worked out like a checkout quote, with offers and taxes). So every hotel, price, review, tour and offer it mentions is real. Only general travel advice (sights, food, seasons) comes from the model itself.

The assistant on a hotel's page (`POST /hotels/{id}/ask`) has the same facts for that one hotel.

If the model fails, runs out of quota or takes more than 25 seconds, the offline rules answer instead.

**Gemini:**

1. Create a key at https://aistudio.google.com/apikey.
2. In `.env`, set `AI_PROVIDER=gemini` and `GEMINI_API_KEY=<your key>`.
3. Restart the server.

The free tier's limits are per Google Cloud project and shown in AI Studio. On the free tier, Google may use what users type to improve its products, so switch to a paid tier before real users chat.

**Claude:**

1. Sign in once in a terminal: `ant auth login` (or set `ANTHROPIC_API_KEY` in `.env`).
2. In `.env`, set `AI_PROVIDER=claude`.
3. Restart the server.

## Running it

From this folder:

```bash
uv sync                                       # first time, and after dependency changes
uv run uvicorn app.main:app --reload --port 8000
```

Open http://127.0.0.1:8000/docs to try every endpoint. Copy `.env.example` to `.env` to change settings, such as connecting Firebase or an AI provider.

**Pointing the Flutter app here.** Pass the address with `--dart-define=API_BASE_URL=...`:

| Where the app runs | `API_BASE_URL` |
| --- | --- |
| Chrome on this computer | `http://127.0.0.1:8000/api` |
| Android emulator | `http://10.0.2.2:8000/api` (the emulator's name for this computer) |
| Android phone on USB | Run `adb reverse tcp:8000 tcp:8000` once per connection, then use `http://127.0.0.1:8000/api` |
| Phone on the same Wi-Fi | Start the server with `--host 0.0.0.0`, allow it through Windows Firewall, then use `http://<this computer's IP>:8000/api` |
| iOS simulator | `http://127.0.0.1:8000/api` (needs a Mac) |

Image links use the address the app called, so every device gets links it can open. In production, set `PUBLIC_BASE_URL` (the server refuses to start without it) so links don't depend on the request.

## Checks

```bash
uv run pytest            # contract tests for every endpoint and model
uv run ruff check .
uv run ruff format --check .
uv run mypy app tests
```

The same checks run on every push and pull request that touches this folder. The workflow is `.github/workflows/backend.yml`, at the repository's root. It runs these checks, runs the tests again on the Firebase emulators, and builds the Docker image.

With the emulators running, the Firestore and Firebase Auth tests run too (otherwise they're skipped). They use their own project and accounts, so they don't touch a local server's data:

```bash
FIRESTORE_EMULATOR_HOST=127.0.0.1:8081 FIREBASE_AUTH_EMULATOR_HOST=127.0.0.1:9099 uv run pytest
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for the layers and the feature map.
