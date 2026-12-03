# Travel Verse backend

This folder is Shashi's Python 3.12 and FastAPI backend for the Travel Verse hotel app. Start with the folder matching your friend's screen under `app/features/`. For example, the frontend's `room-panorama` feature maps to `app/features/room_panorama/`, which will provide the image references for a room's 360° views.

Each product feature groups its HTTP routes, request and response schemas, service logic and Firestore repository. Authentication uses the Firebase client SDK and the token verifier in `app/core/security.py`. The architecture guide lists proposed endpoints, data ownership and integration points for all nine features.

The existing starter exposes `GET /health`, `GET /api/v1/health` and `GET /api/v1/users/me`. The new feature files are placeholders for implementation as each frontend screen is ready.

## Local development

From this folder, run `uv sync --locked` and copy `.env.example` to `.env` on first setup. In one terminal run `firebase emulators:start --project demo-travel-verse`. In another run `uv run fastapi dev app/main.py`. Open `http://127.0.0.1:8000/docs` to see the current API.

See [the feature map and proposed contracts](ARCHITECTURE.md).
