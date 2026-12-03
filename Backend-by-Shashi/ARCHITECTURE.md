# Backend structure for the hotel booking frontend

This structure follows the shared frontend chat: authentication, hotel discovery, location preferences, hotel details, interactive 3D hotel models, 360-degree room panoramas, room booking, AI assistant, and user profile. It sets up boundaries and endpoint ownership. Feature route files are intentionally scaffolds; endpoints beyond `/health` and `/api/v1/users/me` are not implemented yet.

## Layers

1. `app/api/v1/router.py` mounts feature routers and preserves API versioning.
2. Each feature's `router.py` handles HTTP inputs, auth dependencies, and response models.
3. `schemas.py` defines request and response contracts with Pydantic.
4. `service.py` contains feature rules and orchestration; it may call a repository or an external provider adapter.
5. `repository.py` owns Firestore queries and transactions. Routers and services do not issue Firestore calls directly.
6. `app/integrations/` isolates Firebase Storage, maps/geocoding, AI, and payment providers so they can be changed independently.

Firebase sign-up, login, and password recovery happen in the client SDK. FastAPI verifies Firebase ID tokens and checks role and resource ownership. Never accept a role, price, availability, or payment outcome as trusted just because the client sent it.

## Frontend-to-API map

Paths below use `/api/v1`. The current-user GET route already exists. The other feature routes are proposals for the corresponding screens. FastAPI exposes the implemented API contract at `/openapi.json`.

| Frontend feature | Backend module | Planned endpoints |
| --- | --- | --- |
| Authentication | `features/authentication/` + `core/security.py` | Firebase client handles sign-up/sign-in; `GET /users/me` verifies identity |
| Hotel search | `features/hotel_search/` | `GET /hotels`, `POST /hotels/search` |
| Location preferences | `features/location_preferences/` | `GET /locations/search`, `GET/PUT /users/me/location-preferences` |
| Hotel details | `features/hotel_details/` | `GET /hotels/{hotel_id}`, `GET /hotels/{hotel_id}/rooms` |
| 3D hotel model | `features/hotel_3d/` | `GET /hotels/{hotel_id}/3d-model` returns metadata and an asset reference |
| Room panorama | `features/room_panorama/` | `GET /rooms/{room_id}/panoramas` returns viewpoint metadata and asset references |
| Room booking | `features/room_booking/` | `POST /bookings`, `GET /bookings/me`, `GET /bookings/{booking_id}` |
| AI assistant | `features/ai_assistant/` | `POST /ai/chat` returns a grounded reply and hotel recommendation cards |
| User profile | `features/user_profile/` | `GET/PATCH /users/me`, `GET /users/me/saved-hotels`, `PUT/DELETE /users/me/saved-hotels/{hotel_id}` |

Static routes such as `/hotels/search` must be registered before dynamic `/hotels/{hotel_id}` routes. The central router currently lists hotel search before hotel details for that reason.

## Domain decisions to keep in the backend

- Nearby search stores a location/landmark identifier and radius, resolves coordinates through a maps adapter, and reports distances using a consistent unit. Decide on the geocoding/maps provider before enabling live results.
- Dates use ISO 8601. Currency values use integer paise; never floating-point prices.
- Hotel GLB/GLTF files and room panorama images are stored in object storage or a CDN. Firestore stores metadata and references, not binary files. Resolve signed or public URLs only when the relevant viewer opens.
- Load model and panorama metadata on demand. Do not include large media URLs in general hotel search responses.
- Booking creation checks dates, guests, live price, and inventory in a transaction. Payment confirmation is a separate, idempotent server-side step after provider integration is configured.
- AI recommendations must come from the hotel-search service/catalog. Chat may suggest a hotel or link to its detail page; it must not create a booking or claim availability without a fresh backend check.
- Keep user profiles, saved hotels, chat history, and bookings scoped to the verified Firebase UID.

## Firestore collection proposal

- `users/{uid}` — profile, saved hotel IDs, and location preferences.
- `hotels/{hotel_id}` — public catalogue fields, coordinates, amenity IDs, and model metadata reference.
- `hotels/{hotel_id}/rooms/{room_id}` — room type, capacity, inventory reference, and panorama metadata references.
- `bookings/{booking_id}` — owner UID, selected room, date range, quoted total in paise, and status history.
- `chat_sessions/{session_id}` plus `messages` subcollection — owner UID and messages, with a later retention policy.
- `landmarks/{landmark_id}` — normalized landmark name/type and coordinates, or keep provider lookup behind the maps adapter.

Use the Firebase Emulator Suite for local data work. Rules remain deny-by-default until a reviewed feature requires direct client access; sensitive booking and inventory mutations stay behind FastAPI.

## Implementation order

1. Agree on a small OpenAPI contract for hotel list/search and hotel detail; implement catalogue read-only paths with demo emulator data.
2. Add landmark lookup and preference-aware distance filtering.
3. Add room inventory and booking state transitions with transaction/idempotency decisions.
4. Add on-demand 3D/panorama metadata references and storage access policy.
5. Add grounded AI chat over the existing search service.
6. Add profile/saved hotel and booking history endpoints, then provider integrations and deployment configuration.
