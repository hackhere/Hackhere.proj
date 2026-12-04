# Travel Verse API contract

What the Travel Verse Flutter app sends to the backend and what it expects
back. Every request and response here matches a model the frontend already
uses (`lib/data/models/`), so if the backend follows this, the screens can be
connected without changing them.

Version 0.3 (draft), 4 December 2026. 0.2 added bookings, the wishlist and
notifications ([section 6a](#6a-my-bookings-wishlist-notifications)); 0.3 adds
profile editing and account deletion for Settings
([section 6b](#6b-settings-profile-and-account)), proposed by the frontend for the backend team to confirm. Anything marked **Open question** needs
agreement before it is built.

## Contents

1. [Conventions](#1-conventions)
2. [Endpoints at a glance](#2-endpoints-at-a-glance)
3. [Homepage: destinations and offers](#3-homepage)
4. [Hotel search](#4-hotel-search)
5. [Login, create account, forgot password](#5-accounts)
6. [AI chat](#6-ai-chat)
   - 6a. [My bookings, wishlist, notifications](#6a-my-bookings-wishlist-notifications)
   - 6b. [Settings: profile and account](#6b-settings-profile-and-account)
7. [Shared objects](#7-shared-objects)
8. [Errors](#8-errors)
9. [Not covered yet](#9-not-covered-yet)
10. [Open questions](#10-open-questions)

## 1. Conventions

| Topic | Rule |
| --- | --- |
| Base URL | Not fixed in the app. It is set per build (development, staging, production), so every path below is relative, for example `GET {baseUrl}/v1/offers`. |
| Version | All paths start with `/v1`. |
| Format | JSON in both directions, UTF-8. Send `Content-Type: application/json`. |
| Field names | camelCase, as in the examples. |
| Dates | Calendar dates as `YYYY-MM-DD` (for example `2026-12-05`). No times or time zones: check-in and check-out are whole days in the hotel's local time. |
| Money | Whole Indian rupees as integers (`4800` means ₹4,800). No paise, no currency symbol. The app formats it. |
| Ratings | Guest rating out of 5, one decimal place (`4.6`). |
| Phone numbers | Ten-digit Indian mobile number starting with 6–9, digits only, no `+91` (`9876543210`). The app strips spaces, `+91` and a leading `0` before sending. |
| Emails | Trimmed by the app. Treat them as case-insensitive. |
| Images | Absolute `https://` URLs. The app loads them directly and shows a placeholder if one fails. |
| Enums | Fixed camelCase strings, listed with each field. When the app reads responses it will skip a value it does not know instead of failing. |
| Missing values | Leave optional fields out, or send `null`. Never send an empty string to mean "none". |
| Auth | Endpoints marked 🔒 need `Authorization: Bearer <accessToken>` from [login](#51-log-in). Without a valid token, answer `401 unauthorized`: the app then logs the user out and asks them to log in again. |
| CORS (web app) | The web build calls the API from another origin, so the API must answer `OPTIONS` preflight requests and allow the methods `GET, POST, PUT, PATCH, DELETE` and the headers `Authorization, Content-Type, Accept`. Without them the browser blocks wishlist and profile changes. |

## 2. Endpoints at a glance

| Method and path | Used by | Auth |
| --- | --- | --- |
| `GET /v1/destinations` | Homepage destination suggestions | No |
| `GET /v1/offers` | Homepage offers section | No |
| `GET /v1/hotels/search` | Search page results | No |
| `POST /v1/auth/login` | Login page | No |
| `POST /v1/auth/signup` | Create account page | No |
| `POST /v1/auth/password-reset` | Forgot password page | No |
| `POST /v1/chat` | AI chat page | No (see [open questions](#10-open-questions)) |
| `GET /v1/bookings` | My bookings | 🔒 |
| `GET /v1/wishlist` | Wishlist page, hearts on search results | 🔒 |
| `PUT /v1/wishlist/{hotelId}` | Saving a hotel | 🔒 |
| `DELETE /v1/wishlist/{hotelId}` | Removing a saved hotel | 🔒 |
| `GET /v1/notifications` | Notifications | 🔒 |
| `POST /v1/notifications/{id}/read` | Opening one notification | 🔒 |
| `POST /v1/notifications/read-all` | Mark all as read | 🔒 |
| `PATCH /v1/me` | Settings: edit profile | 🔒 |
| `DELETE /v1/me` | Settings: delete account | 🔒 |

## 3. Homepage

### 3.1 Destination suggestions

`GET /v1/destinations`

The list the homepage destination field suggests from as the user types. The
app filters it on the device, so send the whole list (it is short).

**Response `200`**

```json
{
  "destinations": ["Bangalore", "Chennai", "Coimbatore", "Goa", "Hyderabad"]
}
```

| Field | Type | Notes |
| --- | --- | --- |
| `destinations` | string[] | City names, in the order to show them. |

Replaces: `lib/data/mock_data/destination_data.dart`.

### 3.2 Offers

`GET /v1/offers`

The offer cards on the homepage. Users copy the code and use it when they book.

**Response `200`**

```json
{
  "offers": [
    {
      "code": "EARLY20",
      "benefit": "20% off",
      "title": "Early bird stays",
      "terms": "Book at least 30 days before check-in.",
      "imageUrl": "https://cdn.example.com/offers/early20.jpg"
    }
  ]
}
```

| Field | Type | Notes |
| --- | --- | --- |
| `code` | string | The coupon code, shown and copied exactly as sent. Unique. |
| `benefit` | string | Short, for the badge: `"20% off"`, `"Third night free"`. Keep under about 20 characters. |
| `title` | string | Card heading. |
| `terms` | string | One sentence on who or what it applies to. |
| `imageUrl` | string | Card photo. Landscape, at least 800 px wide. |

Send only offers that are live now, in the order to show them. An empty list
hides the section.

Replaces: `lib/data/mock_data/offer_data.dart`.

## 4. Hotel search

`GET /v1/hotels/search`

Called every time the user changes something on the search page: the
destination (after they stop typing), dates, rooms and guests, a filter or the
sort order. The backend filters and sorts; the app shows the list exactly in
the order it arrives.

**Query parameters**

| Parameter | Type | Required | Notes |
| --- | --- | --- | --- |
| `destination` | string | No | City, area or hotel name, as typed. Leave out for "anywhere". Match it against the hotel's city, area and name, ignoring case. |
| `checkIn` | date | Yes | Today or later. |
| `checkOut` | date | Yes | After `checkIn`. At most 395 days from today. |
| `rooms` | integer | Yes | 1 to 6. |
| `guests` | integer | Yes | `rooms` to 12 (every room has at least one guest). |
| `maxPrice` | integer | No | Highest price per night per room, in rupees. Leave out for any price. The app sends multiples of 500 between 2,000 and 14,500. |
| `minRating` | number | No | `4.0` or `4.5`. Leave out for any rating. |
| `amenities` | string | No | Comma-separated [amenity](#72-amenity) values. Hotels must have **all** of them. |
| `sort` | string | No | One of the values below. Default `recommended`. |

| `sort` value | Order |
| --- | --- |
| `recommended` | The backend's own ranking. |
| `priceLow` | `pricePerNight`, lowest first. |
| `priceHigh` | `pricePerNight`, highest first. |
| `rating` | `rating`, highest first. |

**Example**

```
GET /v1/hotels/search?destination=Goa&checkIn=2026-12-05&checkOut=2026-12-06&rooms=1&guests=2&maxPrice=12000&minRating=4.5&amenities=pool,beachAccess&sort=priceLow
```

**Response `200`**

```json
{
  "hotels": [
    {
      "id": "htl_palmera_cliff",
      "name": "Palmera Cliff Resort",
      "area": "Vagator",
      "city": "Goa",
      "rating": 4.8,
      "reviewCount": 2310,
      "pricePerNight": 11500,
      "amenities": ["beachAccess", "pool", "spa", "breakfast"],
      "imageUrl": "https://cdn.example.com/hotels/palmera/cover.jpg"
    }
  ]
}
```

`hotels` is a list of [Hotel](#71-hotel) objects. No matches is `200` with an
empty list, not an error: the app shows "No stays match your search".

`pricePerNight` must be the price for the dates asked for, for one room. The
app works out the total itself: `pricePerNight × nights × rooms`. If prices
vary night to night, send the average, rounded to the rupee.

Only return hotels that have enough rooms free for the whole stay.

**Errors:** `400 invalid_request` with `field` set when a parameter is wrong
(for example `checkOut` before `checkIn`). See [Errors](#8-errors).

Replaces: `SampleHotels.search` in `lib/data/mock_data/sample_hotels.dart`.

## 5. Accounts

### 5.1 Log in

`POST /v1/auth/login`

The login page has one box that takes either an email address or a phone
number. The app works out which it is and sends exactly one of `email` and
`phone`.

**Request**

```json
{ "email": "asha@example.com", "password": "travel2026" }
```

or

```json
{ "phone": "9876543210", "password": "travel2026" }
```

**Response `200`**

```json
{
  "accessToken": "eyJhbGciOi...",
  "expiresIn": 3600,
  "user": {
    "id": "usr_8f2k1",
    "fullName": "Asha Raman",
    "email": "asha@example.com",
    "phone": "9876543210"
  }
}
```

| Field | Type | Notes |
| --- | --- | --- |
| `accessToken` | string | Sent back as `Authorization: Bearer …` on 🔒 endpoints. |
| `expiresIn` | integer | Seconds until the token expires. |
| `user` | [User](#73-user) | The account that logged in. |

**Errors**

| Status | `code` | When |
| --- | --- | --- |
| `401` | `invalid_credentials` | Wrong password, **or** no account with that email or phone. Use the same response for both, so nobody can find out which emails or numbers have accounts. |
| `429` | `too_many_attempts` | Too many failed tries. Include `retryAfter` (seconds). |

**Open question:** refresh tokens and logging out. See
[open questions](#10-open-questions).

### 5.2 Create account

`POST /v1/auth/signup`

**Request**

```json
{
  "fullName": "Asha Raman",
  "email": "asha@example.com",
  "phone": "9876543210",
  "password": "travel2026"
}
```

| Field | Rules the app already checks |
| --- | --- |
| `fullName` | Not empty, trimmed. |
| `email` | Looks like `name@domain.tld`, trimmed. |
| `phone` | Ten digits starting with 6–9. |
| `password` | At least 8 characters, with at least one letter and one number. |

The backend must check the same rules again; the app's checks are only for
quick feedback.

**Response `201`**: the same body as [login](#51-log-in), so the new user is
logged in straight away.

**Errors**

| Status | `code` | When |
| --- | --- | --- |
| `409` | `email_taken` | An account already uses this email. `field`: `email`. |
| `409` | `phone_taken` | An account already uses this phone number. `field`: `phone`. |
| `400` | `invalid_request` | A field breaks a rule above. Set `field`. |

### 5.3 Forgot password

`POST /v1/auth/password-reset`

Sends a link to set a new password, by email or text message depending on what
the user typed.

**Request**: exactly one of `email` and `phone`.

```json
{ "email": "asha@example.com" }
```

**Response `202`** with an empty body.

Return `202` whether or not an account exists for that email or phone, so
nobody can use this page to find out which emails or numbers have accounts.
The app shows "Check your email" (or "Check your messages" for a phone) on
success.

**Errors:** `429 too_many_attempts` when too many links have been asked for.
Anything else shows the user "We couldn't send the link".

The page the link opens (choosing the new password) is not built yet.

## 6. AI chat

`POST /v1/chat`

The app keeps the conversation and sends all of it each time, so the backend
does not need to store chats. The last message is the user's new question.

**Request**

```json
{
  "messages": [
    { "role": "user", "text": "Find hotels near the beach" },
    {
      "role": "assistant",
      "text": "Here are two beach stays in Goa.",
      "hotelIds": ["htl_palmera_cliff", "htl_sandbar_bay"]
    },
    { "role": "user", "text": "Anything under ₹5,000?" }
  ]
}
```

| Field | Type | Notes |
| --- | --- | --- |
| `messages` | object[] | Oldest first. Never empty; the last one has `role` `user`. |
| `messages[].role` | string | `user` or `assistant`. |
| `messages[].text` | string | The message as shown. A user message is at most 2,000 characters. |
| `messages[].hotelIds` | string[] | Assistant messages only: the hotels suggested in that reply, so the model knows what it already showed. |

**Response `200`**

```json
{
  "reply": {
    "role": "assistant",
    "text": "Sandbar Bay Cottages in Palolem is right on the beach at ₹3,900 a night.",
    "hotels": [
      {
        "id": "htl_sandbar_bay",
        "name": "Sandbar Bay Cottages",
        "area": "Palolem",
        "city": "Goa",
        "rating": 4.3,
        "pricePerNight": 3900,
        "imageUrl": "https://cdn.example.com/hotels/sandbar/cover.jpg"
      }
    ]
  }
}
```

| Field | Type | Notes |
| --- | --- | --- |
| `reply.role` | string | Always `assistant`. |
| `reply.text` | string | Plain text, no Markdown. Line breaks (`\n`) are kept. |
| `reply.hotels` | [HotelSuggestion](#74-hotelsuggestion)[] | Cards shown under the reply. Up to 3. Empty list when there are none. |

Hotels in `hotels` must be real hotels from the same data as search (same
`id`s), not made up by the model, because "View hotel" opens them by `id`.

The app shows "Typing…" until the reply arrives. Keep it under about 30
seconds; the app will treat a longer wait as an error (that time limit is not
built into the app yet).

**Errors:** any error status shows "Sorry, I couldn't answer that" with a Try
again button, which sends the same request again. `429 too_many_attempts` is
fine to use for rate limits.

The suggested prompts shown before the first message are fixed in the app for
now.

Replaces: `SampleChatData.reply` in `lib/data/mock_data/sample_chat_data.dart`.

## 6a. My bookings, wishlist, notifications

All of these need the login token (🔒). Without it, or when it has expired,
answer `401` with code `unauthorized`: the app then forgets the session and
asks the user to log in again.

### 6a.1 My bookings

`GET /v1/bookings` 🔒

Every booking of the logged-in user, newest check-in first. The app splits
them into Upcoming and Past by `status`.

**Response `200`**

```json
{
  "bookings": [
    {
      "id": "bkg_7f3a",
      "reference": "TV-8K2Q4M",
      "hotel": {
        "id": "htl_palmera",
        "name": "Palmera Cliff Resort",
        "area": "Vagator",
        "city": "Goa",
        "imageUrl": "https://cdn.example.com/hotels/palmera/cover.jpg"
      },
      "checkIn": "2026-12-20",
      "checkOut": "2026-12-23",
      "rooms": 1,
      "guests": 2,
      "totalPrice": 34500,
      "status": "upcoming"
    }
  ]
}
```

| Field | Type | Notes |
| --- | --- | --- |
| `id` | string | Stable and unique. |
| `reference` | string | Shown to the user and quoted to the hotel. |
| `hotel` | object | `id`, `name`, `area`, `city`, `imageUrl` as in [Hotel](#71-hotel). |
| `checkIn`, `checkOut` | date | |
| `rooms`, `guests` | integer | |
| `totalPrice` | integer | Rupees paid for the whole stay, after any offer. |
| `status` | string | `upcoming`, `completed` or `cancelled`. |

No bookings is `200` with an empty list. Cancelling or changing a booking
isn't part of this version.

### 6a.2 Wishlist

`GET /v1/wishlist` 🔒 returns the saved hotels, most recently saved first:

```json
{ "hotels": [ { "id": "htl_palmera", "name": "Palmera Cliff Resort", "...": "..." } ] }
```

Each is a [Hotel](#71-hotel); `pricePerNight` is the usual price, since no
dates are given.

`PUT /v1/wishlist/{hotelId}` 🔒 saves a hotel and `DELETE
/v1/wishlist/{hotelId}` 🔒 removes it. Both answer `204` with no body, and
both succeed if the hotel is already saved or already removed. An unknown
`hotelId` is `404 not_found`.

The app updates the heart straight away and puts it back if the request
fails.

### 6a.3 Notifications

`GET /v1/notifications` 🔒 returns the user's notifications, newest first:

```json
{
  "notifications": [
    {
      "id": "ntf_19",
      "kind": "booking",
      "title": "Booking confirmed",
      "body": "Palmera Cliff Resort, 20–23 Dec. Reference TV-8K2Q4M.",
      "createdAt": "2026-12-04T09:30:00Z",
      "read": false
    }
  ]
}
```

| Field | Type | Notes |
| --- | --- | --- |
| `id` | string | |
| `kind` | string | `booking`, `offer`, `account` or `general`; picks the icon. Unknown values show as `general`. |
| `title` | string | One line. |
| `body` | string | Up to about 200 characters. Plain text. |
| `createdAt` | string | ISO 8601 date and time with a time zone. The app shows "3 h ago", "Yesterday" or the date. |
| `read` | boolean | |

`POST /v1/notifications/{id}/read` 🔒 marks one as read (when the user opens
it) and `POST /v1/notifications/read-all` 🔒 marks all of them. Both answer
`204` with no body.

## 6b. Settings: profile and account

The Settings page also has a theme choice (light, dark or follow the device).
That is kept on the device and needs nothing from the backend.

### 6b.1 Edit profile

`PATCH /v1/me` 🔒

```json
{ "fullName": "Asha Raman", "phone": "9876543210" }
```

Both fields are sent every time, with the same rules as
[create account](#52-create-account). The email can't be changed here.

`200 OK` with the updated [User](#73-user):

```json
{ "user": { "id": "usr_1", "fullName": "Asha Raman", "email": "asha@example.com", "phone": "9876543210" } }
```

| Status | `code` | When |
| --- | --- | --- |
| 400 | `invalid_request` | A field breaks the rules; `field` names it. |
| 401 | `unauthorized` | Token missing or expired. |
| 409 | `phone_taken` | Another account uses the phone number (`field: "phone"`). The app shows it under the field. |

### 6b.2 Change password

The app reuses [forgot password](#53-forgot-password): it sends
`POST /v1/auth/password-reset` with the logged-in user's email, and the user
sets a new password from the emailed link. No new endpoint.

### 6b.3 Delete account

`DELETE /v1/me` 🔒 deletes the account and everything that belongs to it
(wishlist, notifications; bookings as the law requires). `204` with no body.
The app then logs the user out on the device. `401 unauthorized` if the token
is missing or expired.

## 7. Shared objects

### 7.1 Hotel

A search result.

| Field | Type | Notes |
| --- | --- | --- |
| `id` | string | Stable and unique. Used to open the hotel and to save it to the wishlist. |
| `name` | string | |
| `area` | string | Neighbourhood or road, for example `"Vagator"`. |
| `city` | string | |
| `rating` | number | 0.0 to 5.0. |
| `reviewCount` | integer | 0 or more. |
| `pricePerNight` | integer | Rupees, one room, for the dates searched. |
| `amenities` | [amenity](#72-amenity)[] | The app shows them in this order. |
| `imageUrl` | string | Cover photo, landscape, at least 800 px wide. |

### 7.2 Amenity

| Value | Shown as |
| --- | --- |
| `wifi` | Wi-Fi |
| `pool` | Pool |
| `breakfast` | Breakfast |
| `spa` | Spa |
| `gym` | Gym |
| `parking` | Parking |
| `beachAccess` | Beach access |

Only these can be filtered on. Adding a value means adding it to the app too
(an icon and a label), so agree on new ones first.

### 7.3 User

| Field | Type | Notes |
| --- | --- | --- |
| `id` | string | |
| `fullName` | string | |
| `email` | string | |
| `phone` | string | Ten digits. |

Never include the password or its hash.

### 7.4 HotelSuggestion

A smaller [Hotel](#71-hotel) for chat cards: `id`, `name`, `area`, `city`,
`rating`, `pricePerNight` and `imageUrl`, with the same meanings.
`pricePerNight` is the usual price, since the chat does not ask for dates.

## 8. Errors

Every error response, whatever the status, has this body:

```json
{
  "error": {
    "code": "email_taken",
    "message": "An account already uses this email.",
    "field": "email"
  }
}
```

| Field | Type | Notes |
| --- | --- | --- |
| `code` | string | Fixed, machine-readable. The app decides what to do from this. |
| `message` | string | For logs and developers. The app shows its own wording, not this. |
| `field` | string | Optional. The request field that is wrong, so the app can mark that box. |
| `retryAfter` | integer | Optional, with `429`: seconds to wait. |

| Status | Meaning |
| --- | --- |
| `400` | The request is wrong (`invalid_request`). |
| `401` | Not logged in, wrong credentials or token expired. |
| `404` | Not found (`not_found`). |
| `409` | Clashes with existing data. |
| `429` | Too many requests. |
| `500`, `503` | Server problem. The app shows a "try again" message. |

If the server can't be reached at all, the app shows the same "check your
connection" message as for a `5xx`.

## 9. Not covered yet

These screens are not built yet, so this contract leaves them out on purpose.
They will be added when each screen is built:

- **Hotel details**: "View Hotel" on search results and chat cards opens a
  placeholder. It will need `GET /v1/hotels/{id}`.
- **Booking and payment.**
- **Terms of Service and Privacy Policy** pages: they open placeholders.
- **Setting a new password** from the reset link.
- **Searching from an offer**: "View Hotels" on an offer card. See open
  questions.

## 10. Open questions

1. **Frontend work needed for login errors.** The login page does not wait for
   an answer yet, so it can't show "wrong password" or a loading spinner. The
   frontend will add that; the response above is what it will expect.
2. **Frontend work needed for sign-up errors.** The create account page shows
   one general error for every failure. It will be changed to mark the email
   or phone box for `email_taken` and `phone_taken`.
3. **Token refresh and logout.** Do we use refresh tokens, and is there a
   `POST /v1/auth/logout`? Where should the app store the token?
4. **Chat without logging in.** Is the AI chat open to everyone, or 🔒? It
   calls a paid AI service, so it may need a login or a rate limit per device.
5. **"Preferred location" on the homepage.** The homepage search panel has an
   optional free-text box ("near the airport"). The search page does not send
   it yet. Should search accept it, for example as `near`?
6. **Offers and search.** Should `GET /v1/hotels/search` take an `offerCode`
   to show only hotels where an offer applies?
7. **Paging.** The search page shows every result in one list. Fine for a few
   dozen hotels; past that we should add `page` and `pageSize`.
8. **Hotel IDs.** Any format works as long as it is stable. The examples use
   `htl_…`.
