# Travel Verse API contract: backend proposal for v0.4

From the backend team, 7 December 2026, in reply to contract v0.3. This proposes additions and answers for `docs/API_CONTRACT.md`. Nothing in v0.3 is removed, and every change below is additive: an app built to v0.3 keeps working. Once agreed, merge the sections you accept into the contract and bump it to v0.4.

| Part | What it gives the app | Status |
| --- | --- | --- |
| [1. Hotel details](#1-hotel-details) | `GET /v1/hotels/{id}`, to unblock the hotel details page | Proposed, ready to build against |
| [2. Answers to the open questions](#2-answers-to-the-open-questions) | Decisions on tokens, chat login, paging and the rest | Proposed |
| [3. Changes and clarifications](#3-changes-and-clarifications-to-v03) | Small fixes to sections 1, 5, 6, 6a and 8 | Proposed |
| [4. Staying logged in](#4-staying-logged-in-refresh-tokens) | `refreshToken` and `POST /v1/auth/refresh` | Proposed |
| [5. Booking and payment](#5-booking-and-payment-draft-for-planning) | Endpoint shapes for planning the checkout screens | **Draft only.** Don't build yet. |
| [6. When each part will be ready](#6-when-each-part-will-be-ready-on-the-backend) | The order the backend will deliver endpoints | For planning |

## 1. Hotel details

`GET /v1/hotels/{id}`

The page that "View hotel" opens from search results, chat cards, the wishlist and My bookings.

### 1.1 Query parameters

All four parameters are sent together, or none of them is.

| Parameter | Type | Notes |
| --- | --- | --- |
| `checkIn` | date | Same rules as search (contract section 4) |
| `checkOut` | date | Same rules as search |
| `rooms` | integer | 1 to 6 |
| `guests` | integer | `rooms` to 12 |

Which parameters to send depends on where the page was opened from:

| Opened from | Send |
| --- | --- |
| Search results | The search's dates, rooms and guests |
| Chat cards, wishlist, My bookings | Nothing |

Without dates, prices are the usual nightly prices and room availability is left out. The page should then ask for dates before offering to book.

Sending only some of the four parameters is `400 invalid_request`, with `field` naming the first one missing.

### 1.2 Response `200`

```json
{
  "hotel": {
    "id": "htl_palmera_cliff",
    "name": "Palmera Cliff Resort",
    "area": "Vagator",
    "city": "Goa",
    "rating": 4.8,
    "reviewCount": 2310,
    "pricePerNight": 11500,
    "amenities": ["beachAccess", "pool", "spa", "breakfast"],
    "imageUrl": "https://cdn.example.com/hotels/palmera/cover.jpg",

    "address": "Ozran Beach Road, Vagator, Goa 403509",
    "location": { "latitude": 15.6012, "longitude": 73.7354 },
    "description": "Cliffside rooms above Ozran beach.\nSunset deck and an infinity pool.",
    "photos": [
      { "imageUrl": "https://cdn.example.com/hotels/palmera/cover.jpg", "caption": "Infinity pool" },
      { "imageUrl": "https://cdn.example.com/hotels/palmera/lobby.jpg" }
    ],
    "checkInTime": "14:00",
    "checkOutTime": "11:00",
    "policies": [
      "Government photo ID required at check-in.",
      "Pets are not allowed."
    ],
    "rooms": [
      {
        "id": "rm_palmera_deluxe_sea",
        "name": "Deluxe Sea View",
        "description": "Balcony facing the sea.",
        "maxGuests": 2,
        "beds": "1 king bed",
        "photos": [
          { "imageUrl": "https://cdn.example.com/hotels/palmera/deluxe.jpg" }
        ],
        "pricePerNight": 11500,
        "availability": "available",
        "refundable": true,
        "cancellationPolicy": "Free cancellation until 48 hours before check-in."
      }
    ]
  }
}
```

The first nine fields are the same as the Hotel object, so the existing `Hotel.fromJson` can read the top of `hotel` unchanged. They're the Hotel object from contract section 7.1. The rest are new:

| Field | Type | Notes |
| --- | --- | --- |
| `pricePerNight` | integer | <ul><li>With dates: the cheapest available room for those dates, one room, averaged over the nights. This is always the same number search showed for the same dates.</li><li>Without dates: the usual price.</li></ul> |
| `address` | string | One line, ready to show. |
| `location` | object | `latitude` and `longitude` in decimal degrees, for a map or "Open in Maps". |
| `description` | string | Plain text with no Markdown. `\n` separates paragraphs. |
| `photos` | object[] | At least one; the first is the cover (`imageUrl` above). Each photo has: <ul><li>`imageUrl`: absolute `https://`, landscape, at least 1200 px wide;</li><li>`caption`: optional.</li></ul> |
| `checkInTime`, `checkOutTime` | string | `HH:MM`, 24-hour, hotel local time. |
| `policies` | string[] | Short house rules, one sentence each. Can be empty. |
| `rooms` | [Room](#13-room)[] | See below. Never empty for a listed hotel. |

### 1.3 Room

| Field | Type | Notes |
| --- | --- | --- |
| `id` | string | Stable. Used later to book. |
| `name` | string | |
| `description` | string | Optional. One or two plain sentences. |
| `maxGuests` | integer | Guests allowed in one room. |
| `beds` | string | Ready to show, such as `"1 king bed"` or `"2 single beds"`. |
| `photos` | object[] | Same shape as hotel photos. Can be empty: show the hotel cover then. |
| `pricePerNight` | integer | Rupees for one room. With dates, it's the average over the nights; without dates, the usual price. |
| `availability` | string | **Only sent when dates were sent.** <ul><li>`available`: enough rooms are free for every night.</li><li>`soldOut`: not enough rooms are free on at least one night.</li><li>`tooSmall`: `maxGuests × rooms` is less than `guests`.</li></ul> An unknown value means the room can't be booked. |
| `refundable` | boolean | Whether cancelling gets money back. |
| `cancellationPolicy` | string | Optional. One sentence. Leave out when the hotel hasn't set one. |

Rooms come in this order: available ones first, then cheapest first.

### 1.4 Errors

| Status | `code` | When |
| --- | --- | --- |
| `400` | `invalid_request` | A date or number breaks the rules, or only some of the four parameters were sent. `field` names it. |
| `404` | `not_found` | <ul><li>No hotel has this `id`.</li><li>Or the hotel is no longer listed. This can happen when it's opened from an old booking or the wishlist; show "This hotel is no longer listed".</li></ul> |

### 1.5 Coming later, not in this version

- 360° room photos and 3D models. They will be added as optional fields, which the app can ignore until it has a viewer.
- Guest reviews.
- Room amenities. They would need new icons, so agree the values first, as with section 7.2.

## 2. Answers to the open questions

| # | Question | Backend answer |
| --- | --- | --- |
| 1 | Login errors in the app | No backend input needed. The responses in section 5.1 are final. |
| 2 | Sign-up errors in the app | No backend input needed. `email_taken` and `phone_taken` always set `field`. |
| 3 | Token refresh and logout | <ul><li>Yes to refresh tokens: see [section 4](#4-staying-logged-in-refresh-tokens).</li><li>No logout endpoint for now: logging out means the app deletes both tokens.</li><li>Store the refresh token in the phone's secure storage (Keychain on iOS, Keystore on Android). On the web, keep it in memory only.</li></ul> |
| 4 | Chat without logging in | <ul><li>Open to everyone for now, limited per device to 10 messages a minute and 100 a day.</li><li>Over the limit gets `429 too_many_attempts` with `retryAfter`.</li><li>If costs grow, chat may need a login later; that would come as a contract change first.</li></ul> |
| 5 | "Preferred location" on search | Not yet. The backend needs landmark data first. Keep the box out of the search request; it will come as an optional `near` parameter in a later version. |
| 6 | `offerCode` on search | Not yet. `GET /v1/offers` returns an empty list until codes work at checkout (section 5 below), so the offers section stays hidden. |
| 7 | Paging | <ul><li>Search returns at most 100 hotels, best matches first. That is enough for launch cities.</li><li>`page` and `pageSize` will be added before any city passes that.</li><li>Lists under 🔒 (bookings, wishlist, notifications) return everything for now, for the same reason.</li></ul> |
| 8 | ID formats | Opaque strings: never parse them. Prefixes are only to help debugging: `htl_` hotels, `rm_` rooms, `bkg_` bookings, `ntf_` notifications. User IDs have no prefix. |

## 3. Changes and clarifications to v0.3

### 3.1 Conventions (section 1)

| Topic | Addition |
| --- | --- |
| Base URL | <ul><li>The backend serves the API under `/api`, so the base URL ends in `/api`.</li><li>Locally: `--dart-define=API_BASE_URL=http://127.0.0.1:8000/api` for web and the iOS simulator, and `http://10.0.2.2:8000/api` from the Android emulator.</li><li>Android blocks plain `http://` by default, so allow it for debug builds only.</li></ul> |
| "Today" | Means today's date in India (Asia/Kolkata), for every date rule. |
| Login token lifetime | An `accessToken` lasts one hour (`expiresIn: 3600`). After that, 🔒 endpoints answer `401 unauthorized`. Section 4 lets the app renew it without asking the user. |

### 3.2 Forgot password (section 5.3)

- **Reset links always go by email.** When the user types a phone number, the link goes to that account's email address. Please show "Check your email" in both cases, instead of "Check your messages".
- **The link opens a web page** where the user chooses the new password, then they return to the app and log in. The app doesn't need a "set new password" screen, so that item can come off section 9.
- **Change password** (section 6b.2) works the same way.
- After a password change, existing logins (including refresh tokens) stop working on every device.

### 3.3 AI chat (section 6)

- **At most 50 messages per request.** Send the latest 50 if the conversation is longer. More than 50 is `400 invalid_request` with `field: "messages"`.
- **`hotelIds` on assistant messages are hints.** The backend ignores any it doesn't recognise.

### 3.4 My bookings (section 6a.1)

Bookings still waiting for payment, or never paid, don't appear in `GET /v1/bookings`. The list only ever holds `upcoming`, `completed` and `cancelled`.

### 3.5 Errors (section 8)

Two codes to add:

| Status | `code` | When |
| --- | --- | --- |
| `403` | `forbidden` | Logged in, but not allowed. For example, opening someone else's booking. |
| `500` | `server_error` | Unexpected failure. `message` stays generic. |

Rate limits also apply to login, sign-up and password reset: `429 too_many_attempts` with `retryAfter`, as section 5 already says.

## 4. Staying logged in: refresh tokens

**Additions to the login and sign-up responses (sections 5.1 and 5.2):**

```json
{
  "accessToken": "eyJhbGciOi...",
  "expiresIn": 3600,
  "refreshToken": "AMf-vBx...",
  "user": { "id": "...", "fullName": "...", "email": "...", "phone": "..." }
}
```

| Field | Type | Notes |
| --- | --- | --- |
| `refreshToken` | string | <ul><li>Long-lived.</li><li>Used only with `POST /v1/auth/refresh`; never sent as `Authorization`.</li><li>Keep it secret: secure storage on phones, memory on the web.</li></ul> |

**`POST /v1/auth/refresh`**

```json
{ "refreshToken": "AMf-vBx..." }
```

**Response `200`:** `{ "accessToken", "expiresIn", "refreshToken" }`. Always save the returned `refreshToken`, because it may be a new one.

**Errors:**

| Status | `code` | When |
| --- | --- | --- |
| `401` | `unauthorized` | The refresh token was revoked by a password change or account deletion, or it's invalid. Log the user out. |
| `429` | `too_many_attempts` | Too many refreshes. Includes `retryAfter`. |

**Suggested app behaviour:**

1. When a 🔒 call answers `401 unauthorized`, call refresh once.
2. If refresh succeeds, repeat the original call.
3. If refresh fails, log the user out.

On app start with a saved refresh token, call refresh to restore the session.

## 5. Booking and payment (draft for planning)

> **Draft.** This shows the intended shape so the checkout screens can be planned. Fields may still change. Please don't build against it until it moves into the contract as final.

Payment uses **Razorpay Checkout** (its Flutter package). Card and UPI details go straight to Razorpay and never through our backend or the app's own code.

### 5.1 Steps

| Step | Call | Result |
| --- | --- | --- |
| 1. Price check | `POST /v1/quotes` 🔒 `{hotelId, roomId, checkIn, checkOut, rooms, guests}` | `201 {"quote": {...}}`: <ul><li>`id`;</li><li>the nightly prices, `taxes` and `total`, in rupees;</li><li>`cancellationPolicy` and `refundable`;</li><li>`expiresAt`, about 15 minutes ahead (ISO 8601 with a time zone).</li></ul> A quote doesn't hold the room. |
| 2. Book | `POST /v1/bookings` 🔒 `{quoteId}`, with an `Idempotency-Key` header | `201 {"booking": {...}}` with `status: "pendingPayment"` and `payBy`. The room is held until `payBy`. |
| 3. Start payment | `POST /v1/bookings/{id}/payment` 🔒 | `200` with what Razorpay Checkout needs: `keyId`, `orderId`, `amountPaise`, `currency` and `prefill` (`name`, `email`, `contact`). |
| 4. Confirm | `POST /v1/bookings/{id}/payment/verify` 🔒 `{razorpayOrderId, razorpayPaymentId, razorpaySignature}`, all from Razorpay's success callback | `200 {"booking": {...}}`. The status is `upcoming` once the payment is confirmed. |
| 5. View | `GET /v1/bookings/{id}` 🔒 | One booking, in the same shape as section 6a.1 plus `payBy` and `refundStatus`. |
| 6. Cancel | `GET /v1/bookings/{id}/cancellation` 🔒, then `POST /v1/bookings/{id}/cancel` 🔒 | <ul><li>The `GET` gives a preview: `refundAmount`, `penalty` and `allowed`.</li><li>The `POST` cancels and returns the booking with `status: "cancelled"` and `refundStatus` (`none`, `processing` or `refunded`).</li></ul> |

**Steps 3 and 4 in more detail**

- `amountPaise` is the one exception to the rupees rule, because Razorpay Checkout expects paise. Pass it straight through.
- If step 4 answers `pendingPayment`, the payment is still being processed. Show "Payment processing" and check again with step 5 after a few seconds.
- Don't show "Payment failed" unless the backend says so: the backend may confirm the booking later, when Razorpay notifies it directly.

### 5.2 Rules the app needs to know

- **Prices.** The app never sends a price. Totals always come from the quote.
- **Idempotency key.** Create a new random value (a UUID) when the user taps "Book", and send the same value again if that request is retried. A retry then returns the same booking instead of making a second one.
- **Errors**, all with this contract's error format:

  | Status | `code` | When |
  | --- | --- | --- |
  | `409` | `sold_out` | The room was taken in the meantime. |
  | `409` | `quote_expired` | Get a new quote. |
  | `409` | `price_changed` | Show the new total from a new quote. |
  | `409` | `payment_window_closed` | `payBy` has passed. |

- **New booking status in the app.** `pendingPayment` will appear in single-booking responses (steps 2, 4 and 5), so the app's booking status needs that value. The My bookings list (section 6a.1) never contains it.

### 5.3 Questions for the frontend

1. Will checkout be in the app only, or on the web too? Razorpay's Flutter package covers Android and iOS; the web needs Razorpay's web checkout.
2. Should "Book" be offered from the details page opened without dates? The suggestion is to ask for dates first.

## 6. When each part will be ready on the backend

The backend is built in this order. Each step goes live on the development server when finished, and the app can switch from sample data to the real backend one page at a time.

| Order | Endpoints |
| --- | --- |
| 1 | Error format and CORS for every endpoint, including `PUT`, `PATCH`, `DELETE` and `OPTIONS` |
| 2 | `GET /v1/destinations`, `GET /v1/offers` (empty list) |
| 3 | `GET /v1/hotels/search` |
| 4 | `POST /v1/chat` |
| 5 | `/v1/auth/login`, `/signup`, `/password-reset`, `/refresh`; `PATCH` and `DELETE /v1/me` |
| 6 | `GET /v1/bookings` (empty until booking exists), the wishlist and notifications |
| 7 | `GET /v1/hotels/{id}` (section 1) |
| 8 | Booking and payment (section 5, once final) |

Hotel details (section 1) can be built in the app now against sample data in this shape.
