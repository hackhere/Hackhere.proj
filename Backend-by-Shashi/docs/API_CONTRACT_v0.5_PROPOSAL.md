# Travel Verse API contract: backend proposal for v0.5

From the backend team, 8 December 2026. This follows the v0.4 proposal and replaces its section 5 ("Booking and payment, draft only"). Everything here is built and tested on the backend, so the app can build against it now. Like v0.4, every change is additive: an app built to v0.4 keeps working.

All examples below are real responses from the server, run locally with the demo data. Money is in whole rupees, except `amountPaise`, which goes straight to Razorpay. The full schemas are at `/docs` on a running server.

| Part | What it gives the app |
| --- | --- |
| [1. Booking](#1-booking) | Quote, book, pay, then confirm: the checkout screens |
| [2. Paying with Razorpay](#2-paying-with-razorpay) | What to pass to Razorpay Checkout, and a mock for debug builds |
| [3. Cancelling](#3-cancelling) | Showing the refund first, then cancelling |
| [4. Offers](#4-offers) | Offers are real now, and codes work at checkout |
| [5. 360° photos and 3D rooms](#5-360-photos-and-3d-rooms) | `has360` and `has3d` on hotels, and tour endpoints |
| [6. Other changes](#6-other-changes) | Booking statuses, deleting accounts, request IDs, limits, longer chat replies, saved chats, hotel locations for the map, preferred location |
| [7. Supplier and admin portals](#7-supplier-and-admin-portals) | Endpoints for the partner and staff screens, for later |
| [8. Error codes](#8-new-error-codes) | Every new code in one table |
| [9. Hotel page extras](#9-hotel-page-extras) | Picking a room number, asking about a hotel, and reviews |

## 1. Booking

The flow, each step 🔒 (logged in):

1. `POST /v1/quotes`: a price for a stay, valid for 15 minutes. It holds nothing.
2. `POST /v1/bookings`: books the quote and **holds the rooms for 15 minutes** while the guest pays.
3. `POST /v1/bookings/{id}/payment`: the values for Razorpay Checkout.
4. `POST /v1/bookings/{id}/payment/verify`: sends Checkout's result. The booking is then `upcoming`.

If the guest doesn't pay by `payBy`, the hold ends and the booking becomes `expired`. To try again, get a new quote.

### 1.1 `POST /v1/quotes` 🔒

```json
{
  "hotelId": "htl_tidewater_marina",
  "roomId": "rm_tidewater_city",
  "checkIn": "2027-01-15",
  "checkOut": "2027-01-17",
  "rooms": 1,
  "guests": 2,
  "offerCode": "WELCOME10"
}
```

`offerCode` is optional. Dates, rooms and guests follow the same rules as search.

`roomNumber` is optional too: the room the guest picked on the floor plan (section 9.1). Send it only for a hotel that has a floor plan, and only when `rooms` is 1. The quote then has `"roomNumber": "304"`, and the booking's `room` has `"number": "304"`.

Response `201`:

```json
{
  "quote": {
    "id": "qte_9e3882a65394e2b7",
    "hotelId": "htl_tidewater_marina",
    "roomId": "rm_tidewater_city",
    "checkIn": "2027-01-15",
    "checkOut": "2027-01-17",
    "rooms": 1,
    "guests": 2,
    "nights": [
      { "date": "2027-01-15", "price": 6000 },
      { "date": "2027-01-16", "price": 6000 }
    ],
    "subtotal": 12000,
    "discount": 1200,
    "taxes": 0,
    "total": 10800,
    "offerCode": "WELCOME10",
    "refundable": true,
    "cancellationPolicy": "Free cancellation until 24 hours before check-in. After that, one night's price is charged.",
    "expiresAt": "2026-12-07T21:08:04Z"
  }
}
```

Show these lines on the review screen:

- `nights`: the price of one room for each night;
- `subtotal`, `discount` and `taxes`;
- `total`, which is what the guest pays;
- `cancellationPolicy`, shown as written.

`taxes` is 0 until the tax rates are confirmed; the screen should still show the line.

Errors:

| Status and code | When | What the app does |
| --- | --- | --- |
| `400 offer_not_applicable`, `field: "offerCode"` | The code is unknown, expired, used up, or doesn't fit this stay. `message` says which, for example "This code isn't valid." | Show the message under the code field |
| `409 sold_out` | Not enough rooms left for these dates | Ask the guest to pick another room or dates |
| `409 room_taken`, `field: "roomNumber"` | The picked room is booked or held for one of these nights | Reload the floor plan; ask the guest to pick again |
| `400 invalid_request`, `field: "roomNumber"` | This room type has no room with that number, or `rooms` isn't 1 | A bug in the app: use numbers from the floor plan |
| `404 not_found` | The hotel or room isn't listed | Go back |

### 1.2 `POST /v1/bookings` 🔒

Header: `Idempotency-Key`, **required**. Make a new random value (such as a UUID) when the guest taps Book. Send the same value again if you retry after a timeout, so a retry never books twice.

```json
{ "quoteId": "qte_9e3882a65394e2b7" }
```

Response `201` (or `200` when it's a retry of a booking already made):

```json
{
  "booking": {
    "id": "bkg_47182753d0fa370c",
    "reference": "TV-RMB3Y2",
    "hotel": {
      "id": "htl_tidewater_marina",
      "name": "Tidewater Hotel",
      "area": "Marina Beach",
      "city": "Chennai",
      "imageUrl": "http://127.0.0.1:8000/media/demo/htl_tidewater_marina-1.png"
    },
    "checkIn": "2027-01-15",
    "checkOut": "2027-01-17",
    "rooms": 1,
    "guests": 2,
    "totalPrice": 10800,
    "status": "pendingPayment",
    "room": { "id": "rm_tidewater_city", "name": "City View Twin" },
    "subtotal": 12000,
    "discount": 1200,
    "taxes": 0,
    "offerCode": "WELCOME10",
    "refundable": true,
    "cancellationPolicy": "Free cancellation until 24 hours before check-in. After that, one night's price is charged.",
    "payBy": "2026-12-07T21:08:04Z",
    "refundStatus": "none",
    "refundAmount": 0
  }
}
```

`reference` is what the guest quotes to the hotel. Show `payBy` as a countdown on the payment screen.

Errors:

| Status and code | When | What the app does |
| --- | --- | --- |
| `409 quote_expired` | More than 15 minutes since the quote | Get a new quote and show the new price |
| `409 quote_used` | This quote was booked with a different `Idempotency-Key` | Open My bookings |
| `409 sold_out` | Someone took the last room since the quote | Ask the guest to choose again |
| `409 room_taken`, `field: "roomNumber"` | Someone took the picked room since the quote | Reload the floor plan; get a new quote |
| `409 offer_unavailable` | The offer ran out since the quote | Get a new quote |
| `409 idempotency_key_reused`, `field: "Idempotency-Key"` | The key was used for a different quote | A bug in the app: make a new key for each new booking |
| `503 bookings_paused` | Staff have paused new bookings for a short while | Show the message; try again later |

### 1.3 Single bookings

- `GET /v1/bookings/{id}` 🔒 returns the same `booking` object as above. Another user's booking is `404`.
- `GET /v1/bookings` 🔒 (the My bookings list, contract 6a.1) is unchanged. It still shows only `upcoming`, `completed` and `cancelled` bookings: unpaid and expired ones stay out of the list.

`status` on a single booking can be any of these five:

| `status` | Meaning |
| --- | --- |
| `pendingPayment` | Booked and rooms held; waiting for payment until `payBy` |
| `upcoming` | Paid; the stay is ahead |
| `completed` | Paid; check-out has passed |
| `cancelled` | Cancelled by the guest (see `refundStatus`) |
| `expired` | Never paid; the rooms were released |

## 2. Paying with Razorpay

### 2.1 `POST /v1/bookings/{id}/payment` 🔒

No body. Calling it again returns the same order, so it's safe to call each time the payment screen opens.

```json
{
  "payment": {
    "provider": "razorpay",
    "keyId": "rzp_test_...",
    "orderId": "order_...",
    "amountPaise": 1080000,
    "currency": "INR",
    "bookingId": "bkg_47182753d0fa370c",
    "payBy": "2026-12-07T21:08:04Z",
    "prefill": {
      "name": "Asha Raman",
      "email": "asha@example.com",
      "contact": "+919876543210"
    }
  }
}
```

Open Checkout with the `razorpay_flutter` package, using these options:

| Option | Value |
| --- | --- |
| `key` | `keyId` |
| `order_id` | `orderId` |
| `amount` | `amountPaise` |
| `currency` | `currency` |
| `name` | `"Travel Verse"` |
| `prefill` | `prefill` (`name`, `email` and `contact`) |

Never compute the amount in the app; always pass `amountPaise` through.

Errors:

| Status and code | When |
| --- | --- |
| `409 already_paid` | The booking is already paid: open it |
| `409 payment_window_closed` | `payBy` has passed: the booking is now `expired` |
| `503 payments_unavailable` | Razorpay can't be reached: try again shortly. The rooms stay held meanwhile. |

### 2.2 `POST /v1/bookings/{id}/payment/verify` 🔒

Send the three values from Checkout's success callback:

```json
{
  "razorpayOrderId": "order_...",
  "razorpayPaymentId": "pay_...",
  "razorpaySignature": "e398ff1f..."
}
```

The response is the `booking` object.

- If `status` is `upcoming`, show the confirmation.
- If it is still `pendingPayment`, the payment is processing. Call `GET /v1/bookings/{id}` again every few seconds for up to a minute.

The backend also hears from Razorpay directly. So if the app closes before calling verify, the booking is still confirmed, and the guest gets a "Booking confirmed" notification.

`400 payment_invalid` means the values don't match this booking's payment. Don't show the booking as paid.

If the guest closes Checkout or the payment fails, nothing changes: the booking stays `pendingPayment` until `payBy`, and they can try again.

Two rare cases need no extra screens:

- If a payment arrives after `payBy`, the backend confirms the booking when the room is still free. Otherwise it refunds the payment in full and sends a "Booking not completed" notification.
- A second payment for the same booking is refunded automatically.

### 2.3 Debug builds: the mock provider

While developing, the server uses a mock provider (`"provider": "mock"`) that moves no money. Instead of opening Razorpay Checkout, debug builds call:

`POST /v1/dev/payments/{orderId}/pay` (no login)

It returns exactly what Checkout would give:

```json
{
  "razorpayOrderId": "order_mock4f80f58b930a",
  "razorpayPaymentId": "pay_mock4f70469ec886",
  "razorpaySignature": "e398ff1ffc4bdfb9b3d97ac6a8c2de7c88d9b91c5f91ac12c5f724f3217fb2cb"
}
```

Send it to `/payment/verify` as usual. This endpoint doesn't exist on the production server, so release builds must use Checkout whenever `provider` is `razorpay`.

## 3. Cancelling

### 3.1 `GET /v1/bookings/{id}/cancellation` 🔒

Show this before asking the guest to confirm:

```json
{
  "cancellation": {
    "allowed": true,
    "refundAmount": 10800,
    "penalty": 0
  }
}
```

When `allowed` is false, `message` says why, for example after check-in time or for a non-refundable rate. Hide the Cancel button in that case.

### 3.2 `POST /v1/bookings/{id}/cancel` 🔒

No body. It returns the `booking` with `status: "cancelled"`, plus:

- `refundAmount`;
- `refundStatus`: `processing` (usually 5 to 7 working days to reach the guest's bank) or `refunded`.

The guest gets a notification when the refund is sent.

Cancelling an unpaid (`pendingPayment`) booking simply releases it.

`409 cannot_cancel` comes with a `message` to show.

## 4. Offers

`GET /v1/offers` (contract 3.2) now returns real offers in the same shape. The app's offer cards should show `code`. Tapping a card can copy the code, or fill it in on the next quote.

```json
{
  "offers": [
    {
      "code": "WELCOME10",
      "benefit": "10% off your first stay",
      "title": "Welcome to Travel Verse",
      "terms": "Up to ₹1,500 off stays of ₹3,000 or more. Once per guest. Demo offer.",
      "imageUrl": "http://127.0.0.1:8000/media/demo/offer_welcome10.png"
    }
  ]
}
```

A code is applied by sending `offerCode` with the quote (section 1.1). The two demo offers are placeholders until the real ones are decided.

## 5. 360° photos and 3D rooms

### 5.1 Two new fields on hotel details

`GET /v1/hotels/{id}` now has two new fields:

- `has360` (boolean): the hotel has at least one 360° photo;
- `has3d` (boolean): it has at least one 3D room model.

Show the "360° view" and "3D room" buttons only when they're true.

### 5.2 `GET /v1/hotels/{id}/tours`

No login needed. This lists the hotel's tours without their files:

```json
{
  "tours": [
    {
      "id": "tour_palmera_cliff_lounge_suite",
      "kind": "model",
      "title": "Villa living room in 3D",
      "roomId": "rm_palmera_villa",
      "posterUrl": "http://127.0.0.1:8000/media/demo/tours/lounge-suite-poster.jpg",
      "sample": true
    },
    {
      "id": "tour_palmera_cliff_sundowner_overlook",
      "kind": "panorama",
      "title": "Cliff-top lawn",
      "posterUrl": "http://127.0.0.1:8000/media/demo/tours/sundowner_overlook-poster.jpg",
      "sample": true
    }
  ]
}
```

- `kind` is either `panorama` (a 360° photo) or `model` (3D).
- `roomId` is present when the tour shows one room type.
- `sample: true` marks demo content. Label it, for example with "Sample", because it doesn't show this hotel.

### 5.3 `GET /v1/tours/{id}`

No login needed. Call this when the viewer opens:

```json
{
  "tour": {
    "id": "tour_palmera_cliff_sundowner_overlook",
    "kind": "panorama",
    "title": "Cliff-top lawn",
    "posterUrl": "http://127.0.0.1:8000/media/demo/tours/sundowner_overlook-poster.jpg",
    "sample": true,
    "hotelId": "htl_palmera_cliff",
    "file": {
      "url": "http://127.0.0.1:8000/media/demo/tours/sundowner_overlook.jpg",
      "format": "image/jpeg",
      "sizeBytes": 1804629
    },
    "viewer": { "initialHeading": -115.0 }
  }
}
```

How to use the file:

- **Panoramas** are equirectangular images (2:1, `image/jpeg` or `image/png`). Start the view facing `initialHeading` degrees: **0 is the centre of the photo, and positive turns right** (towards the photo's right edge), so -115 is a little under a third of the way round to the left. The poster shows exactly that first view, so the two should match when the viewer opens.
- **Models** are binary glTF (`.glb`), with no Draco or meshopt compression, so `model_viewer_plus` shows them without fetching a decoder. They use metres, with +y up, and the room's front faces +z.
- **`file.url` can stop working.** For real tours it is a link that lasts 15 minutes; `file.expiresAt` says when. Fetch the tour again for a new link. Don't store the link.

### 5.4 The demo tours

Every demo hotel now has real-looking tours: 41 in all, 2 to 4 per hotel.

- **13 different 360° photos.** Hotel rooms, lounges, a café, a ballroom, a veranda, a beach, a cliff-top lawn and a sea-view terrace, 4096 × 2048 px and 0.5–1.8 MB each.
- **2 different 3D rooms**, about 3.5 MB each. One is a heritage bedroom, shown for 4 hotels. The other is a lounge suite, shown for 5. The walls hide themselves when the camera is outside them, so the room can be turned and seen into like a dollhouse.

All are CC0 (public-domain) material from Poly Haven. They're real places and furniture, but not these hotels, so they keep `sample: true`.

Each file is served once per hotel that uses it, at a fixed `/media/demo/tours/...` link with no `expiresAt`.

## 6. Other changes

### 6.1 Deleting an account

`DELETE /v1/me` (contract 6b) now answers `409 has_active_bookings` while the user has a paid stay still to come. Show the message: they need to cancel those bookings first.

Otherwise the account is deleted. As before, the response is `204`. Unpaid bookings are released.

### 6.2 Request IDs

Every response has an `X-Request-ID` header. When reporting a problem, include it so the backend can find the request in the logs. The app may send its own `X-Request-ID` (8 to 64 letters, digits, `.`, `_` or `-`); the server then uses that one.

### 6.3 Limits

- **Request size.** A request body over 1 MB answers `413 request_too_large`. File uploads (section 7) have their own limits.
- **Request rate.** More than 600 requests a minute from one IP address answers `429 too_many_attempts` with `retryAfter`, the same format as the chat and login limits.

### 6.4 Longer chat replies

The chat (contract 6) is now a trip planner as well. It can plan a trip day by day and give the full picture of a hotel: rooms, prices, cancelling, reviews, tours and offers. These replies can run to about 20 short lines. The request and response don't change, and there are still at most 3 hotel cards.

- `text` is still plain text, with line breaks. Some lines start with `• `.
- The chat bubble should grow to fit, or scroll, rather than cut the text off.
- The assistant on a hotel's page (section 9.2) can also give a longer answer when asked for everything about the hotel.

### 6.5 Saved chats

When the user is signed in, the AI chat now keeps their conversations on their account, so they can open them again after logging out and back in, or on another device. Guests' chats aren't kept.

**Saving.** Send the login token with `POST /v1/chat` when there is one. The chat stays open to guests, but a bad or expired token is now refused with `401`, as on 🔒 endpoints. Signed in, the response has a `chatId`:

```json
{
  "reply": {
    "role": "assistant",
    "text": "Here are 2 hotels in Goa with beach access:
Palmera Cliff Resort, Vagator: ₹11,500 a night…",
    "hotels": [
      {
        "id": "htl_palmera_cliff",
        "name": "Palmera Cliff Resort",
        "area": "Vagator",
        "city": "Goa",
        "rating": 4.8,
        "pricePerNight": 11500,
        "imageUrl": "http://127.0.0.1:8000/media/demo/htl_palmera_cliff-1.png"
      }
    ]
  },
  "chatId": "chat_a0a2e118eb063dc7"
}
```

Send that `chatId` in the body with every later message of the same conversation; leave it out to start a new chat. For guests `chatId` is `null`. If the chat was deleted meanwhile, perhaps on another device, the message starts a new chat with a new `chatId`, so use the one in each response.

```json
{ "messages": [ … ], "chatId": "chat_a0a2e118eb063dc7" }
```

**`GET /v1/me/chats` 🔒** lists them, newest first, at most 50. The title is the first question, cut to 60 characters. Older chats are deleted as new ones start.

```json
{
  "chats": [
    {
      "id": "chat_a0a2e118eb063dc7",
      "title": "A quiet beach stay in Goa for 2 nights",
      "updatedAt": "2026-12-09T18:11:18Z",
      "messageCount": 2
    }
  ]
}
```

**`GET /v1/me/chats/{id}` 🔒** opens one, oldest message first, with the hotel cards each reply showed:

```json
{
  "id": "chat_a0a2e118eb063dc7",
  "title": "A quiet beach stay in Goa for 2 nights",
  "createdAt": "2026-12-09T18:11:18Z",
  "updatedAt": "2026-12-09T18:11:18Z",
  "messages": [
    { "role": "user", "text": "A quiet beach stay in Goa for 2 nights", "hotels": [] },
    {
      "role": "assistant",
      "text": "Here are 2 hotels in Goa with beach access:
Palmera Cliff Resort, Vagator: ₹11,500 a night…",
      "hotels": [{ "id": "htl_palmera_cliff", "name": "Palmera Cliff Resort", "…": "…" }]
    }
  ]
}
```

To carry on an opened chat, send its messages as usual (assistant ones with their `hotelIds`) plus the new question, and its `id` as `chatId`.

**`DELETE /v1/me/chats/{id}` 🔒** deletes one: `204`. Another person's chat, or one already deleted, is `404 chat_not_found`. Deleting the account (6.1) deletes all of its chats.

### 6.6 Hotel locations, for the map

Every Hotel (contract 7.1) now has a `location`, in search results and the wishlist, so the search page's Map button can show all the results as pins without opening each hotel:

```json
"location": { "latitude": 15.6012, "longitude": 73.7354 }
```

It is the same field the hotel details already had. Nothing else in a Hotel changed. The smaller hotel cards in chat replies (contract 7.4) don't have it.

### 6.7 Preferred location

This answers v0.4 open question 5. `GET /v1/hotels/search` takes an optional `near` (at most 100 characters): the home page's "Preferred location" box, sent as typed.

- A named place picks that place: `baga beach`, `Charminar`, `chennai airport`, `majestic`.
- Otherwise a kind of place picks every place of that kind: `beach`, `airport`, `railway station` (or `train`), `city centre`.
- Anything else is ignored, and the search is the same as without `near`.

`near` never hides a hotel. Each result gets `nearby`, the closest matching place within 25 km in a straight line, or `null` when none is that close. With the `recommended` sort, the closest hotels come first and those with `nearby: null` come last; any other sort is kept as it is. The response also says what `near` was understood as, so the app can show it, or `null` when nothing was recognised. Searching `destination=goa&near=baga beach`:

```json
{
  "hotels": [
    { "id": "...", "name": "Palmera Cliff Resort", "area": "Vagator", "...": "...",
      "nearby": { "name": "Baga Beach", "distanceKm": 5.1 } },
    { "id": "...", "name": "Blue Door Inn", "area": "Fontainhas, Panaji", "...": "...",
      "nearby": { "name": "Baga Beach", "distanceKm": 10.8 } },
    { "id": "...", "name": "Sandbar Bay Cottages", "area": "Palolem", "...": "...",
      "nearby": null }
  ],
  "near": "Baga Beach"
}
```

For a kind of place, `near` is a phrase such as `"the beach"` or `"the airport"`. `nearby` is only in search results, never in the wishlist. The places are beaches, airports, railway stations, city centres and main sights in the five demo cities; more come with new cities.

## 7. Supplier and admin portals

These are for the partner and staff screens, if the app gets them. They need no change to the guest screens, so they can wait. Each endpoint is 🔒; without the right role it answers `403 forbidden`.

### 7.1 Suppliers (hotel partners)

**Joining.** Any user can apply. A manager for the chosen region approves the application, and the applicant then owns a supplier organisation.

| Endpoint | What it does |
| --- | --- |
| `POST /v1/supplier/applications` | Apply: business name, contact, address, `regionIds`, optional GSTIN |
| `GET /v1/supplier/applications` | My applications and their status |
| `GET /v1/supplier/organisation` | The organisation and its members |
| `POST /v1/supplier/organisation/staff` | Add staff by email (owner only) |
| `DELETE /v1/supplier/organisation/staff/{uid}` | Remove staff (owner only) |

**Hotels and rooms.** Hotel content goes live only after review. Rates and availability change at once, with no review.

| Endpoint | What it does |
| --- | --- |
| `GET /v1/supplier/hotels` | My hotels: `status` is `draft`, `pending`, `approved` or `rejected`; `live` and `listed` show whether guests can see it |
| `POST /v1/supplier/hotels` | Start a hotel as a draft |
| `GET /v1/supplier/hotels/{id}` | Get a hotel's draft |
| `PUT /v1/supplier/hotels/{id}` | Edit the draft. Send the `version` you loaded; `409 version_conflict` means someone else changed it. |
| `POST /v1/supplier/hotels/{id}/submit` | Send the draft for review |
| `GET /v1/supplier/hotels/{id}/rooms/{roomId}/calendar?from=&to=` | Price, rooms for sale, booked and closed, night by night |
| `PUT /v1/supplier/hotels/{id}/rooms/{roomId}/calendar` | Change the nights from `from` up to `to`: set or reset `price` and `rooms`, or open and close nights. `409 below_booked` if rooms would drop below bookings. |

**Room numbers.** For the guests' floor plan (section 9.1), a draft can number its rooms. Give the hotel's `floors`, and on each room type `units`, such as `[{"number": "101", "floor": 1}]`, one for each of `totalRooms`. Floor 0 is the ground floor. Each number can be used once in the hotel. Leave `units` empty for rooms the hotel assigns itself; they get no floor plan. Numbers go live with the rest of the draft. A number booked for a night still to come can't be removed or changed: approval answers `409 rooms_in_use`.

**Uploads and tours.**

| Endpoint | What it does |
| --- | --- |
| `POST /v1/supplier/uploads` | Get a link to upload a photo, 360° photo or 3D model (`kind`, `contentType`, `sizeBytes`). Upload the file to `target.url` with `target.method` and `target.headers`. |
| `POST /v1/supplier/uploads/{id}/complete` | Check the uploaded file. `400 invalid_file` comes with the reason. |
| `GET /v1/supplier/uploads/{id}` | An upload's status |
| `GET` and `POST /v1/supplier/hotels/{id}/tours` | List tours, or send a 360° photo or 3D model for review |
| `DELETE /v1/supplier/tours/{id}` | Withdraw a tour |

**Bookings.**

| Endpoint | What it does |
| --- | --- |
| `GET /v1/supplier/bookings?hotelId=` | Paid and cancelled bookings at my hotels. Payment details aren't included. |

Upload rules:

| Kind | Format | Size and shape |
| --- | --- | --- |
| Photo | JPEG, PNG or WebP | Landscape, at least 1200 px wide, at most 10 MB |
| 360° photo | JPEG or PNG | Exactly 2:1, at least 2048 px wide, at most 30 MB |
| 3D model | GLB | At most 50 MB |

### 7.2 Managers and admins

**Managers** review what suppliers send in their own regions. Admins can review everywhere.

| Endpoint | What it does |
| --- | --- |
| `GET /v1/admin/queue` | Applications, hotels and tours waiting for review, oldest first |
| `GET /v1/admin/applications/{id}`, `/hotels/{id}`, `/tours/{id}` | One item to review. A hotel review also shows what guests see now. |
| `POST /v1/admin/{applications\|hotels\|tours}/{id}/decision` | `{"decision": "approve" or "reject", "version", "reason"}`. A reason is required to reject. |
| `GET /v1/admin/stats?from=&to=` | Bookings, room nights and revenue by region |
| `GET /v1/admin/regions` | Regions and their cities |

Decision rules:

- Nobody can review their own work: `403 self_review`.
- A decided item answers `409 already_decided`.
- A stale `version` answers `409 version_conflict`.

**Admins only.**

| Endpoint | What it does |
| --- | --- |
| `GET /v1/admin/users?email=` | Find a user |
| `GET /v1/admin/staff` | Managers and admins |
| `PUT /v1/admin/users/{uid}/access` | Set a user's roles (`manager`, `admin`) and regions. The last admin can't be removed: `409 last_admin`. |
| `PUT` and `DELETE /v1/admin/regions/{id}` | Create, change or delete a region |
| `GET /v1/admin/offers`, `PUT /v1/admin/offers/{code}` | Manage offers |
| `GET` and `PUT /v1/admin/switches` | Pause or resume new bookings |
| `GET /v1/admin/organisations` | Supplier organisations |
| `PUT /v1/admin/organisations/{id}/suspension` | Suspend or restore a supplier. Suspending hides its hotels from guests. |
| `POST /v1/admin/organisations/{id}/hotels` | Hand an existing hotel to a supplier |
| `GET /v1/admin/audit` | Who changed what, newest first |

## 8. New error codes

All of these use the contract's error format (section 8). Codes from v0.4 are unchanged.

| Code | Status | Where |
| --- | --- | --- |
| `offer_not_applicable` | 400 | Quote with an `offerCode` that doesn't apply |
| `sold_out` | 409 | Quote, book |
| `quote_expired`, `quote_used` | 409 | Book |
| `idempotency_key_reused` | 409 | Book |
| `offer_unavailable` | 409 | Book |
| `bookings_paused` | 503 | Book |
| `already_paid`, `payment_window_closed` | 409 | Start payment |
| `payments_unavailable` | 503 | Start payment, verify |
| `payment_invalid` | 400 | Verify |
| `cannot_cancel` | 409 | Cancel |
| `has_active_bookings` | 409 | `DELETE /me` |
| `request_too_large` | 413 | Any request |
| `forbidden` | 403 | Portal endpoints without the role |
| `organisation_suspended` | 403 | Supplier changes while suspended |
| `self_review` | 403 | Reviewing your own work |
| `version_conflict`, `already_decided` | 409 | Portal edits and decisions |
| `in_review`, `nothing_to_submit` | 409 | Editing or sending a hotel |
| `below_booked`, `rooms_in_use` | 409 | Rates calendar, hotel approval |
| `invalid_file` | 400 | Upload check |
| `last_admin`, `city_in_other_region`, `region_in_use`, `hotel_managed` | 409 | Admin tools |
| `room_taken` | 409 | Quote, book with a `roomNumber` |
| `not_reviewable`, `already_reviewed` | 409 | Writing a review |
| `chat_not_found` | 404 | Opening or deleting a saved chat |

## 9. Hotel page extras

The app already calls these three. They answer `404` on older servers, which the app treats as "not offered".

### 9.1 `GET /v1/hotels/{id}/rooms/{roomId}/layout`

The floor plan for one room type: which room numbers it has, floor by floor, and which are free. Open to everyone.

Query: `checkIn`, `checkOut`, `rooms` and `guests`, as in search. Send all four or none. Without them every room shows `available: true`.

Response `200`:

```json
{
  "layout": {
    "hotelId": "htl_tidewater_marina",
    "hotelName": "Tidewater Hotel",
    "room": {
      "id": "rm_tidewater_city",
      "name": "City View Twin",
      "maxGuests": 2,
      "beds": "2 single beds",
      "photos": [{ "imageUrl": "http://127.0.0.1:8000/media/demo/rm_tidewater_city.png" }],
      "pricePerNight": 6000,
      "availability": "available",
      "refundable": true,
      "cancellationPolicy": "Free cancellation until 24 hours before check-in. After that, one night's price is charged."
    },
    "floorCount": 4,
    "floors": [
      {
        "number": 3,
        "rooms": [
          { "number": "301", "available": true },
          { "number": "302", "available": true },
          { "number": "303", "available": true },
          { "number": "304", "available": false }
        ]
      }
    ]
  }
}
```

(Shortened: this room type has six rooms on each of floors 3 and 4.)

- `room` is the same object as in hotel details. `floorCount` is the whole hotel's; `floors` lists only the floors this room type is on.
- A room is `available: false` when it's booked or held for any of the nights, or when the room type itself has nothing left.
- `404 not_found` when the hotel assigns these rooms itself. There's no floor plan then, so skip the picker and quote without `roomNumber`. In the demo, the cottages, huts, garden rooms and the villa work this way.

The picked number goes in the quote (section 1.1). It's held with the booking for 15 minutes, kept once paid, and freed on cancelling or expiry.

### 9.2 `POST /v1/hotels/{id}/ask`

Questions about one hotel, on its page. The body and the reply are the same as chat's (contract 6c), but the answers are only about this hotel: times, prices, rooms, amenities, cancelling, rules, location and tours. Open to everyone, and limited like chat (`429 too_many_attempts`).

```json
{ "messages": [{ "role": "user", "text": "What time is check-in, and is there a pool?" }] }
```

Response `200`:

```json
{
  "reply": {
    "role": "assistant",
    "text": "Yes, Tidewater Hotel has a pool.\nCheck-in is from 14:00 and check-out is by 11:00.",
    "hotels": []
  }
}
```

`hotels` is always empty here. An unknown hotel is `404`. A `GET` on this path answers `405`, which the app uses to check that it exists.

### 9.3 Reviews

**Reading.** `GET /v1/hotels/{id}/reviews`, open to everyone:

```json
{
  "rating": 4.8,
  "reviewCount": 2001,
  "reviews": [
    {
      "id": "rev_3f0c2a9d1b7e4c55",
      "authorName": "Asha R.",
      "rating": 5,
      "text": "Lovely sea view.",
      "stayedIn": "2026-11"
    }
  ]
}
```

- `rating` and `reviewCount` are the hotel's, the same as in hotel details.
- `reviews` are the newest 20 that have text, newest first. A rating with no text counts but isn't listed.
- `authorName` is the first name and last initial. `stayedIn` is the check-in month.
- The demo hotels have no reviews yet, so the list starts empty.

**Writing.** `POST /v1/bookings/{id}/review` 🔒

```json
{ "rating": 5, "text": "Lovely sea view." }
```

`rating` is 1 to 5. `text` is optional, at most 2000 characters. Response `201`:

```json
{
  "review": {
    "id": "rev_3f0c2a9d1b7e4c55",
    "rating": 5,
    "text": "Lovely sea view.",
    "stayedIn": "2026-11",
    "createdAt": "2026-12-07T04:30:00Z",
    "hidden": false
  }
}
```

The rating counts in the hotel's at once.

- `GET /v1/bookings/{id}/review` 🔒 returns the same object, or `404` until the stay is reviewed. Use it to choose between "Write a review" and showing the review on a past booking.
- `409 not_reviewable`: the stay isn't paid, was cancelled, or hasn't reached its check-out day.
- `409 already_reviewed`: one review per stay; it can't be changed.
- Another user's booking is `404`.

**Hiding (admins).** `GET /v1/admin/reviews?hotelId=` lists a hotel's reviews, hidden ones too. `PUT /v1/admin/reviews/{id}/visibility` with `{"hidden": true, "reason": "..."}` hides the text (a reason is required); `{"hidden": false}` shows it again. The rating still counts while the text is hidden. Both are in the audit log.

When an account is deleted, its reviews stay, under the name "Former guest".

Once you agree, merge the sections you accept into `docs/API_CONTRACT.md` as v0.5. If something doesn't fit the screens, say which part and we'll change it before you build.
