# Four API additions the app is ready for (not in contract v0.5)

From: frontend · To: backend team · Date: 2026-12-08

The app now follows contract v0.5 (offers, tours, `has360`/`has3d`,
`X-Request-ID`, the new error codes). Four parts of the app use things that
v0.5 doesn't have. Until they exist, the app hides those parts, so nothing is
broken. If you add them in the shapes below, the parts come back with no app
change.

How the app tells whether each one exists: a `404` (or `405`) from these
paths means "not built yet". So please return `404 not_found` for a missing
hotel or room only after the route exists, as usual.

## 1. Hotel reviews: `GET /v1/hotels/{hotelId}/reviews`

Shown on the hotel details page. Public, no login needed.

```json
{
  "rating": 4.6,
  "reviewCount": 1284,
  "reviews": [
    {
      "id": "rev_1",
      "authorName": "Priya S.",
      "rating": 5,
      "text": "Lovely staff and a great view.",
      "stayedIn": "2026-10"
    }
  ]
}
```

- `rating` (0–5, one decimal) and `reviewCount` cover all reviews.
- `reviews`: the newest few, about 5 (the app shows all it gets). `rating` is a whole
  number 1–5. `stayedIn` is a year and month, `YYYY-MM`.

## 2. Ask about this hotel: `POST /v1/hotels/{hotelId}/ask`

The assistant on the hotel details and room pages. It answers questions
about this one hotel only, like the search assistant does for all hotels.

Request:

```json
{
  "messages": [
    { "role": "user", "text": "Is breakfast included in the Deluxe room?" }
  ]
}
```

`messages` is the whole conversation so far, oldest first, ending with the
user's new question. `role` is `user` or `assistant`.

Response:

```json
{ "reply": { "text": "Yes, the Deluxe King includes breakfast for two." } }
```

- `reply.hotels` is optional and can be left out here.
- Please answer `GET` on this path with `405 method_not_allowed` (FastAPI
  does this already for a POST-only route): the app sends a `GET` to check
  that the route exists before showing the assistant.
- The same limits as the search assistant are fine (`413 request_too_large`,
  `429 too_many_attempts`).

## 3. Room inclusions: a field on each room in `GET /v1/hotels/{hotelId}`

Shown as "What's included" chips and filter buttons on the room page. Add an
optional list to each object in `hotel.rooms`:

```json
{ "id": "room_deluxe", "name": "Deluxe King", "inclusions": ["breakfast", "wifi"] }
```

Allowed values: `breakfast`, `wifi`, `parking`, `airportPickup`,
`lateCheckout`, `minibar`. The app ignores values it doesn't know, and an
empty or missing list hides the section.

## 4. Room floor plan: `GET /v1/hotels/{hotelId}/rooms/{roomId}/layout`

Lets the guest pick a floor and a room number after choosing a room type.
Without it the app skips straight to booking and says "the hotel assigns your
room". Public, no login needed.

Query (all optional, the same as the hotel search): `checkIn`, `checkOut`
(`YYYY-MM-DD`), `rooms`, `guests`. With dates, `available` reflects those
dates; without them, rooms that are in service.

```json
{
  "layout": {
    "hotelId": "htl_123",
    "hotelName": "Seaside Grand",
    "room": { "...": "the same room object as in GET /v1/hotels/{hotelId}" },
    "floorCount": 12,
    "floors": [
      {
        "number": 4,
        "rooms": [
          { "number": "401", "available": true },
          { "number": "402", "available": false }
        ]
      }
    ]
  }
}
```

- `floorCount`: the building's floors above the lobby, for drawing it.
- `floors`: only the floors that have this room type. Floor 1 is the first
  floor above the lobby.
- `number` on a room is a string (some hotels use `12A`).

If this is added, the booking request should take the picked room. Today
the app sends `floor` and `roomNumber` only when the guest picked one, and
leaves them out otherwise. That can be settled when booking (M5) is built.
