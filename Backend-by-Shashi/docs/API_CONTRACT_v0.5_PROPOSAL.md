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
| [6. Other changes](#6-other-changes) | Booking statuses, deleting accounts, request IDs, limits |
| [7. Supplier and admin portals](#7-supplier-and-admin-portals) | Endpoints for the partner and staff screens, for later |
| [8. Error codes](#8-new-error-codes) | Every new code in one table |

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
      "id": "tour_sample_tidewater_model",
      "kind": "model",
      "title": "Sample 3D room (not this hotel)",
      "posterUrl": "http://127.0.0.1:8000/media/demo/tour_sample_tidewater_model.png",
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
    "id": "tour_sample_tidewater_model",
    "kind": "model",
    "title": "Sample 3D room (not this hotel)",
    "posterUrl": "http://127.0.0.1:8000/media/demo/tour_sample_tidewater_model.png",
    "sample": true,
    "hotelId": "htl_tidewater_marina",
    "file": {
      "url": "http://127.0.0.1:8000/media/demo/sample-room.glb",
      "format": "model/gltf-binary",
      "sizeBytes": 920
    },
    "viewer": { "initialHeading": 0.0 }
  }
}
```

How to use the file:

- **Panoramas** are equirectangular images (2:1, `image/jpeg` or `image/png`). Start the view facing `initialHeading` degrees.
- **Models** are binary glTF (`.glb`). The `model_viewer_plus` package can show them.
- **`file.url` can stop working.** For real tours it is a link that lasts 15 minutes; `file.expiresAt` says when. Fetch the tour again for a new link. Don't store the link.

## 6. Other changes

### 6.1 Deleting an account

`DELETE /v1/me` (contract 6b) now answers `409 has_active_bookings` while the user has a paid stay still to come. Show the message: they need to cancel those bookings first.

Otherwise the account is deleted. As before, the response is `204`. Unpaid bookings are released.

### 6.2 Request IDs

Every response has an `X-Request-ID` header. When reporting a problem, include it so the backend can find the request in the logs. The app may send its own `X-Request-ID` (8 to 64 letters, digits, `.`, `_` or `-`); the server then uses that one.

### 6.3 Limits

- **Request size.** A request body over 1 MB answers `413 request_too_large`. File uploads (section 7) have their own limits.
- **Request rate.** More than 600 requests a minute from one IP address answers `429 too_many_attempts` with `retryAfter`, the same format as the chat and login limits.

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

Once you agree, merge the sections you accept into `docs/API_CONTRACT.md` as v0.5. If something doesn't fit the screens, say which part and we'll change it before you build.
