# Authentication feature

The React and Flutter clients use Firebase Auth for sign-up, sign-in, sign-out, and password reset. They send the Firebase ID token to FastAPI as a bearer token. `app/core/security.py` verifies it; role checks live in `app/deps.py`. Never store raw passwords or create a parallel password system in this API. Add role assignment only through a trusted admin workflow.
