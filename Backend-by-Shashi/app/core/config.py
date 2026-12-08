from decimal import Decimal
from typing import Literal, Self

from pydantic import BaseModel, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class TaxSlab(BaseModel):
    """Tax on a room night priced up to `up_to_paise` (None: any price above the
    previous slab). Slabs are checked in order."""

    up_to_paise: int | None = None
    percent: Decimal


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "local"

    # Accounts. "memory" keeps them in this process (lost on restart, no emails) for
    # trying the app before Firebase is connected; refused in production. "firebase"
    # needs FIREBASE_WEB_API_KEY and a service account (FIREBASE_CREDENTIALS_FILE, or
    # Google's default credentials).
    auth_provider: Literal["memory", "firebase"] = "memory"
    firebase_web_api_key: SecretStr | None = None
    firebase_credentials_file: str | None = None
    firebase_project_id: str | None = None
    firebase_auth_emulator_host: str | None = None
    firestore_emulator_host: str | None = None
    allowed_origins: list[str] = [
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:8080",
        "http://localhost:8080",
    ]
    api_v1_prefix: str = "/api/v1"

    # Where the app reaches this server; image links are built from it. Leave it empty
    # while developing: links then use the address the app called, so the web app, the
    # Android emulator and a phone all get links they can open. Required in production.
    public_base_url: str | None = None
    # Where hotels, wishlists, notifications and bookings are kept. "memory": the demo
    # hotels from app/demo/catalogue.json and per-user data lost on restart.
    # "firestore": the Firestore database (or its emulator, with FIRESTORE_EMULATOR_HOST).
    data_store: Literal["memory", "firestore"] = "memory"
    # Serve the demo pictures, and allow loading the demo hotels. Refused in production.
    demo_data: bool = True

    # AI chat. "offline" answers with simple rules. "claude" and "gemini" ask that model,
    # and fall back to the rules if it fails. Claude without ANTHROPIC_API_KEY uses the
    # credentials from `ant auth login`; Gemini needs GEMINI_API_KEY.
    ai_provider: Literal["offline", "claude", "gemini"] = "offline"
    anthropic_api_key: SecretStr | None = None
    gemini_api_key: SecretStr | None = None
    # Empty means each provider's default model.
    ai_model: str | None = None
    ai_effort: Literal["low", "medium", "high"] = "low"
    # Chat messages allowed per caller (by IP address).
    chat_per_minute: int = 10
    chat_per_day: int = 100

    # Tax added to room prices, by nightly price: JSON such as
    # [{"up_to_paise": 750000, "percent": 5}, {"percent": 18}]. Empty adds no tax. The
    # rates must come from the accountant, not from this example.
    room_tax_slabs: list[TaxSlab] = []

    # Payments. "mock" moves no money and lets the app's debug build pay through
    # /api/v1/dev/payments/...; refused in production. "razorpay" needs all three keys
    # (test-mode keys while developing).
    payment_provider: Literal["mock", "razorpay"] = "mock"
    razorpay_key_id: str | None = None
    razorpay_key_secret: SecretStr | None = None
    razorpay_webhook_secret: SecretStr | None = None
    # Background jobs (unpaid holds, missed payments, refunds) every minute inside the
    # server. Turn off when a scheduler calls /api/v1/internal/jobs/run instead, which
    # needs JOBS_TOKEN in the X-Jobs-Token header.
    run_jobs: bool = True
    jobs_token: SecretStr | None = None

    # Uploaded files (supplier photos, 360° photos, 3D models). "local" keeps them in
    # LOCAL_STORAGE_DIR, with links signed by FILE_URL_SECRET (random per run when
    # empty); refused in production. "firebase" uses the project's Storage bucket
    # (FIREBASE_STORAGE_BUCKET, such as my-project.firebasestorage.app).
    file_storage: Literal["local", "firebase"] = "local"
    local_storage_dir: str = "var/storage"
    file_url_secret: SecretStr | None = None
    firebase_storage_bucket: str | None = None

    # Accounts treated as admins while developing, to try the portals before the first
    # real admin exists (`python -m app.features.admin.make_admin`). Refused in production.
    dev_admin_emails: list[str] = []

    # Logs: "json" (one line per event, for the hosting platform's log viewer) or
    # "console" (readable). Empty means json in production, console elsewhere.
    log_format: Literal["json", "console"] | None = None
    log_level: str = "INFO"
    # Error reports to Sentry when set. No personal data is sent.
    sentry_dsn: SecretStr | None = None
    sentry_traces_sample_rate: float = 0.0
    # Largest request body, except file uploads (which have their own limits).
    max_body_bytes: int = 1_000_000
    # Requests allowed per IP address per minute, across the API (0: no limit).
    requests_per_minute: int = 600
    # Proxies in front of the server that add to X-Forwarded-For (1 on Cloud Run).
    # 0 uses the connection's own address.
    trusted_proxy_hops: int = 0

    @model_validator(mode="after")
    def _no_demo_data_in_production(self) -> Self:
        if self.app_env == "production" and self.demo_data:
            raise ValueError("DEMO_DATA must be false when APP_ENV is production.")
        if self.app_env == "production" and not self.public_base_url:
            raise ValueError("PUBLIC_BASE_URL must be set when APP_ENV is production.")
        if self.app_env == "production" and self.data_store != "firestore":
            raise ValueError("DATA_STORE must be firestore when APP_ENV is production.")
        if self.app_env == "production" and self.auth_provider != "firebase":
            raise ValueError("AUTH_PROVIDER must be firebase when APP_ENV is production.")
        if self.app_env == "production" and self.payment_provider != "razorpay":
            raise ValueError("PAYMENT_PROVIDER must be razorpay when APP_ENV is production.")
        if self.payment_provider == "razorpay" and not (
            self.razorpay_key_id and self.razorpay_key_secret and self.razorpay_webhook_secret
        ):
            raise ValueError(
                "PAYMENT_PROVIDER=razorpay needs RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET and "
                "RAZORPAY_WEBHOOK_SECRET."
            )
        if self.app_env == "production" and self.dev_admin_emails:
            raise ValueError("DEV_ADMIN_EMAILS must be empty when APP_ENV is production.")
        if self.app_env == "production" and self.file_storage != "firebase":
            raise ValueError("FILE_STORAGE must be firebase when APP_ENV is production.")
        if self.file_storage == "firebase" and not self.firebase_storage_bucket:
            raise ValueError("FILE_STORAGE=firebase needs FIREBASE_STORAGE_BUCKET.")
        if self.auth_provider == "firebase" and self.firebase_web_api_key is None:
            raise ValueError("AUTH_PROVIDER=firebase needs FIREBASE_WEB_API_KEY.")
        self.public_base_url = (self.public_base_url or "").rstrip("/") or None
        return self


settings = Settings()
