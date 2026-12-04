# Travel Verse frontend: implementation modules

The Flutter frontend split into modules: one shared foundation, then one module
per page. Each module is finished and checked (loading, empty, error and every
screen size) before the next one starts. The backend calls follow
[API_CONTRACT.md](API_CONTRACT.md).

## Checklist

| # | Module | Status |
| --- | --- | --- |
| 0 | Foundation | ✅ Completed |
| 1 | Homepage | ✅ Completed |
| 2 | Search | ✅ Completed |
| 3 | Login | ✅ Completed |
| 4 | Create account | ✅ Completed |
| 5 | Forgot password | ✅ Completed |
| 6 | AI chat | ✅ Completed |
| 7 | Hotel details | 🚫 Blocked: no API yet |
| 8 | Wishlist | ✅ Completed |
| 9 | My bookings | ✅ Completed |
| 10 | Notifications | ✅ Completed |
| 11 | Settings and profile | ✅ Completed |

Legend: ⬜ pending · ⏳ in progress · ✅ completed · 🚫 blocked.

**Order.** Foundation first, because every page uses it. Then the homepage
(where users start), search (the main task), the three account pages (login
comes before anything that needs an account), and AI chat. Modules 7–11 need
endpoints that are not in the API contract yet, so they wait for the contract
first. Booking and payment are out of scope for the frontend for now.

**How each module is checked.** `flutter analyze` with no issues; a web build;
the layout check at ten screen sizes from 320×640 to 1920×1080 with no
overflow; screenshots of the loading, empty, error and normal states on phone
and desktop; and the API path tested against a local stand-in server that
answers as the contract says. Widget tests are written for each module but
can't run on this machine (Windows blocks Flutter's test runner).

## Missing backend: how the app behaves

The app reads the backend address when it is built:

    flutter run --dart-define=API_BASE_URL=https://api.example.com

Without it, nothing pretends to work:

- Hotels, offers and destinations come from sample data, and the page says
  **"Sample data: the backend isn't connected"**.
- The AI chat answers from sample replies, with the same note.
- Login, create account and forgot password **fail** with "The account
  service isn't connected yet". No fake success.

---

## 0. Foundation

**Purpose.** Everything the pages share, so no page repeats it.

**Features**

- Theme, colours, text styles, input styles (exists).
- Shared widgets: buttons, images with a fallback, logo, bottom bar, menu
  (exist), plus a sample-data notice.
- Navigation: every route opens its real screen. The bottom bar and menu work
  the same on every page.
- API access: one client that adds the base URL, JSON, the login token and a
  30-second time limit, and turns the contract's error body into an
  `ApiException`.
- Authentication state: who is logged in, kept for the session. The menu and
  top bar show the user's name and a Log out button.
- Repositories: one per backend area. Pages ask a repository; the repository
  calls the API, or uses sample data or reports "not connected".

**Files**

| Area | Files |
| --- | --- |
| App | `lib/app/app.dart`, `routes.dart`, `theme.dart`, `app_services.dart` (new) |
| API | `lib/core/api/api_config.dart`, `api_client.dart`, `api_exception.dart` (new) |
| Auth state | `lib/core/auth/auth_session.dart` (new) |
| Repositories | `lib/data/repositories/content_repository.dart`, `hotel_repository.dart`, `auth_repository.dart`, `chat_repository.dart` (new) |
| Models | `lib/data/models/*` (add JSON reading), `app_user.dart` (new) |
| Widgets | `lib/core/widgets/*`, `sample_data_notice.dart` (new) |

**Depends on.** Package `http` (requests). No other new packages.

**Done when**

- [x] Every route opens its real screen once its module is done; placeholders
      only for modules 7–11.
- [x] The API client turns timeouts, no connection and the contract's error
      body into `ApiException`, tested against the stand-in server.
- [x] Logging in updates the menu and top bar; Log out clears them.
- [x] Without `API_BASE_URL`, sample data is labelled and account actions fail
      with a clear message.

## 1. Homepage

**Purpose.** Where users start: search for a stay and see current offers.

**Features.** Hero with the search panel (destination with suggestions,
check-in and check-out, rooms, guests, preferred location); offers carousel
with copyable codes; top bar with logo, login or the user's name, and menu;
bottom bar.

**Files.** `lib/features/home/screens/home_screen.dart`;
`widgets/hero_section.dart`, `hotel_search_panel.dart`, `search_field.dart`,
`offers_section.dart`, `offer_card.dart`, `home_app_bar.dart`.

**Depends on.** Foundation. APIs: `GET /v1/offers`, `GET /v1/destinations`.

**Done when**

- [x] Search opens the search page with the destination, dates, rooms and
      guests filled in.
- [x] Offers show a loading state, hide when there are none, and show an
      error with Try again.
- [x] Destination suggestions come from the API, falling back to typing freely
      if they fail to load.

## 2. Search

**Purpose.** Find a hotel for given dates and guests.

**Features.** Destination box, dates, rooms and guests; filters for price,
rating and amenities (beside the results on desktop, a sheet on phones);
sorting; result cards with photo, rating, amenities, price per night and
total; save to wishlist (on the device only until module 8); bottom bar and
menu.

**Files.** `lib/features/search/screens/search_screen.dart`;
`widgets/search_header.dart`, `guests_sheet.dart`, `filter_panel.dart`,
`results_toolbar.dart`, `hotel_result_card.dart`, `search_states.dart`.

**Depends on.** Foundation. API: `GET /v1/hotels/search`.

**Done when**

- [x] Opens with what was searched on the homepage.
- [x] Loading, no results, error with Try again, and results all show
      correctly on phone and desktop.
- [x] A late answer to an old search never replaces a newer one.

## 3. Login

**Purpose.** Log in with an email address or phone number and a password.

**Features.** One box for email or phone; password with show and hide;
"Forgot password?"; link to create an account; a spinner while checking;
"wrong email, phone or password" on `401`; a wait message on `429`.

**Files.** `lib/features/auth/screens/login_screen.dart`;
`widgets/login_form.dart`, `account_field.dart`, `password_field.dart`,
`auth_layout.dart`, `auth_photo_panel.dart`; `utils/account_input.dart`.

**Depends on.** Foundation (auth state). API: `POST /v1/auth/login`.

**Done when**

- [x] Success stores the session and returns to the page the user came from.
- [x] Every failure shows a message and keeps what was typed.

## 4. Create account

**Purpose.** Make an account and log in straight away.

**Features.** Name, email, phone, password with a live checklist; links to
the terms and privacy policy; the email or phone box is marked when it is
already used.

**Files.** `lib/features/auth/screens/sign_up_screen.dart`;
`widgets/sign_up_form.dart`; `utils/password_rules.dart`.

**Depends on.** Module 3's shared auth widgets. API: `POST /v1/auth/signup`.

**Done when**

- [x] `email_taken` and `phone_taken` mark the right box; other errors show a
      message.
- [x] Success logs the user in and closes the account pages.

## 5. Forgot password

**Purpose.** Ask for a link to set a new password.

**Features.** Email or phone; "Check your email" or "Check your messages"
afterwards, with Send again; wait message on `429`.

**Files.** `lib/features/auth/screens/forgot_password_screen.dart`;
`widgets/forgot_password_form.dart`.

**Depends on.** Module 3. API: `POST /v1/auth/password-reset`.

**Done when**

- [x] Shows the confirmation only after the backend accepts the request.

## 6. AI chat

**Purpose.** Ask for hotel suggestions in plain words.

**Features.** Suggested prompts; messages with hotel cards; Typing…; error
with Try again; New chat; bottom bar and menu.

**Files.** `lib/features/ai_chat/screens/ai_chat_screen.dart`;
`widgets/assistant_avatar.dart`, `chat_empty_state.dart`,
`chat_input_bar.dart`, `chat_message_bubble.dart`,
`hotel_suggestion_card.dart`, `typing_indicator.dart`.

**Depends on.** Foundation. API: `POST /v1/chat`.

**Done when**

- [x] Sends the whole conversation and shows the reply with its hotel cards.
- [x] Failures and slow answers (over 30 seconds) show Try again.

## 8–10. Wishlist, My bookings, Notifications

**Purpose.** The user's own data, opened from the menu.

**Features.** All three: menu with the open page highlighted, bottom bar
with no tab selected, pull to refresh, loading, empty and error states with
Try again. With a backend they ask the user to log in, reload on login, and
log the user out on `401`. Without one they show sample data with a notice.

- *Wishlist:* the hearts in search and on this page share one list
  (`WishlistStore`). Changes show at once and are undone if the backend
  refuses; snackbars offer View, Undo or Log in.
- *My bookings:* Upcoming and Past tabs (past = completed and cancelled),
  cards with status, reference, dates, guests and total; View hotel.
- *Notifications:* newest first, unread dot; tap marks one read, Mark all
  as read marks all; both undone with a message if the backend refuses.

**Files.** `lib/features/wishlist/` (`screens/wishlist_screen.dart`,
`wishlist_actions.dart`), `lib/features/bookings/` (`screens/bookings_screen.dart`,
`widgets/booking_card.dart`), `lib/features/notifications/`
(`screens/notifications_screen.dart`, `widgets/notification_tile.dart`);
`lib/data/models/booking.dart`, `app_notification.dart`;
`lib/data/repositories/booking_repository.dart`, `notification_repository.dart`,
`wishlist_store.dart`; `lib/core/widgets/app_page_scaffold.dart`,
`status_message.dart`.

**Depends on.** Foundation, Login, Search (hotel card). API: contract 6a.

**Done when**

- [x] Each page shows loading, empty, error and login-needed states.
- [x] Requests carry the token; a `401` logs the user out.
- [x] Wishlist changes from search appear on the Wishlist page, and failed
      changes are undone.

## 11. Settings and profile

**Purpose.** Theme, account and legal pages in one place.

**Features.** Theme: System, Light or Dark, applied at once to every page and
saved on the device. Account (logged in): name, email and phone; Edit
profile (name, phone; a taken number shows under the field); Change password
(emails a reset link); Log out; Delete account (asks first). Logged out: Log
in and Create account. Support and legal: Terms of Service, Privacy Policy
(placeholders), open-source licences, app version.

**Files.** `lib/features/settings/` (`screens/settings_screen.dart`,
`widgets/settings_section.dart`, `account_dialogs.dart`);
`lib/core/settings/app_settings.dart`; `lib/core/constants/app_colors.dart`
(light and dark palettes, read with `context.colors`); `lib/app/theme.dart`.

**Depends on.** Foundation, Login. API: contract 6b (`PATCH`/`DELETE /v1/me`)
and the existing password reset.

**Done when**

- [x] Every page reads its colours from the theme, so dark mode covers the
      whole app.
- [x] The theme choice survives a reload.
- [x] Each account action shows progress, errors in place, and a
      confirmation.

## 7. Blocked module

Opens a "coming soon" placeholder until the API contract covers it.

| Module | Needs in the API contract |
| --- | --- |
| 7. Hotel details | `GET /v1/hotels/{id}`: photos, description, rooms, policies |

## Progress notes

Short notes added as each module is finished: what works, what was checked,
and what is still missing.

### 0. Foundation ✅

- **Works:** `ApiClient` (base URL from `API_BASE_URL`, JSON, Bearer token,
  30 s limit, contract errors as `ApiException`); `AuthSession`; four
  repositories; `AppScope`; routes for search and AI chat with shared
  `goHome`, `openTab` and `open`; menu shows the user and Log out; homepage
  top bar shows the first name; `SampleDataNotice`.
- **Tested:** 15 checks against the stand-in server: search query and
  sorting, unknown amenity skipped, empty results, 400 with `field`, 401, 404,
  429 with `retryAfter`, 500, 202 with no body, offers, destinations, chat,
  no server, non-JSON reply, 30 s timeout. Navigation homepage → Search →
  AI Chat in the browser.
- **Remaining:** the session is lost when the app closes (token storage is an
  open question in the contract).

### 1. Homepage ✅

- **Works:** offers and destination suggestions load from the repository;
  offers show placeholder cards while loading, an error with Try again, and
  the section hides when there are none; the sample-data notice shows
  without a backend; Search Hotels opens the search page with everything
  filled in; the bottom bar switches pages.
- **Tested:** in the browser against the stand-in server: API offers, slow
  offers (placeholders), failing offers (error), no offers (hidden), a
  suggestion only the API knows ("Shillong"), and the search request it
  sends. Sample mode on a phone. No overflow at ten sizes.
- **Remaining:** "View Hotels" on an offer opens all hotels, because offers
  can't filter hotels yet (API contract, open question 6). "Preferred
  location" isn't sent to search yet (open question 5).

### 2. Search ✅

- **Works:** results from `GET /v1/hotels/search` with every filter and sort
  sent as the contract says; sample-data notice without a backend; heading
  says "Searching…", "No stays in …" or "Stays in …" after an error; the
  heart says plainly that saving lasts only for this visit. Opening a page
  by its web address (such as `/#/hotels`) now works.
- **Tested:** in the browser against the stand-in server: results, no
  results, server error, loading, the 30 s timeout turning into the error
  state, a rating filter from the phone sheet (`minRating=4.5` sent, badge
  shows 1). No overflow at ten sizes.
- **Remaining:** the wishlist needs its API (module 8); "View Hotel" opens a
  placeholder until hotel details (module 7).

### 3. Login ✅

- **Works:** `POST /v1/auth/login` with the email or phone; spinner while
  waiting; messages for wrong details (401), too many tries (429, with the
  wait), no connection, and no backend; what was typed stays; success
  returns to the previous page with the name in the top bar and the account
  and Log out in the menu.
- **Tested:** each of those against the stand-in server, the request body,
  Log out, phone and desktop layouts, no overflow at ten sizes. Two new
  widget tests (not runnable here).
- **Remaining:** the session ends when the app closes (token storage); the
  login page has no on-screen back button, only the system or browser back.

### 4. Create account ✅

- **Works:** `POST /v1/auth/signup`; `email_taken` and `phone_taken` mark
  that box; other failures use the shared messages; success logs in and
  returns to where the user started. Login and Create account replace each
  other, so going back and forth never stacks pages.
- **Tested:** both "already used" cases, success, no backend, the request
  body, and back-and-forth navigation ending on the homepage; no overflow at
  ten sizes. Two new widget tests.
- **Remaining:** the Terms of Service and Privacy Policy pages aren't
  written; their links open placeholders.

### 5. Forgot password ✅

- **Works:** `POST /v1/auth/password-reset`; "Check your email" or "Check
  your messages" only after a `202`; what was typed on the login page is
  filled in; messages for too many requests (with the wait), server errors,
  no connection and no backend. Server errors on all three account pages now
  say the problem is on our side rather than blaming the connection.
- **Tested:** success, 500, 429, no backend, and arriving from the login
  page with the email filled in; no overflow at ten sizes.
- **Remaining:** the page the emailed link opens (setting the new password)
  isn't built and has no API yet.

### 6. AI chat ✅

- **Works:** `POST /v1/chat` with the whole conversation, including the
  hotel IDs already suggested; replies with hotel cards; Try again after a
  failure; the bottom bar (AI Chat highlighted) and menu replace the old back
  button; without a backend the note under the box says the answers are
  samples.
- **Tested:** a reply with a hotel card from the stand-in server, the
  request body, a failing question, opening a hotel card, phone and desktop
  layouts; no overflow at ten sizes.
- **Remaining:** suggested prompts are fixed in the app; hotel cards open a
  placeholder until module 7.

### 8–10. Wishlist, My bookings, Notifications ✅

- **Works:** all three pages, in sample mode and against the stand-in
  backend (contract 6a): logged out → login prompt → log in → data loads;
  bookings in tabs; wishlist add from search (`PUT`) and remove (`DELETE`)
  with Undo; mark one / all notifications read; unknown notification kinds
  show as general.
- **Tested:** screenshots at phone and desktop size; server error, empty
  list, refused wishlist change (undone, with a message), expired login
  (`401` → logged out → login prompt); no overflow at ten screen sizes;
  `flutter analyze` clean; model and date-format checks pass. Widget tests
  are in `test/account_pages_test.dart` (not run here: Windows blocks
  `flutter_tester`).
- **Backend still needed:** the 6a endpoints, and CORS that allows `PUT` and
  `DELETE` for the web build. The login is kept in memory only, so closing
  the app logs the user out. Booking a stay and cancelling a booking are
  not in the contract (they need payment). View hotel still opens the
  hotel details placeholder (module 7).

### 11. Settings and profile ✅

- **Works:** dark mode on every page (colours moved from fixed constants to
  a light and a dark palette in the theme); System / Light / Dark saved on
  the device (`shared_preferences`, the one new package); edit profile,
  change password, log out and delete account against the stand-in backend.
- **Tested:** screenshots of every page in dark mode and of Settings in
  both; Light chosen while the device is dark survives a reload; profile
  saved, taken phone number shown under the field, reset link sent, delete
  account failing (message in the dialog) and succeeding (logged out); no
  overflow at ten screen sizes; `flutter analyze` clean. Widget tests in
  `test/settings_screen_test.dart` (not run here).
- **Backend still needed:** `PATCH /v1/me` and `DELETE /v1/me` (contract
  6b), with `PATCH` allowed in CORS. Changing the email, and the Terms and
  Privacy pages, are not built.
