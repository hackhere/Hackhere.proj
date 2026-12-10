# Travel Verse: hotel booking frontend (Flutter)

Homepage, hotel search, login, create account, forgot password and AI
chat, linked together. The plan, module by module, is in
[docs/FRONTEND_PLAN.md](docs/FRONTEND_PLAN.md).

## Run

    flutter pub get
    flutter run -d chrome

That runs without a backend: hotels, offers and chat answers are sample data
(each page says so), and login, create account and forgot password show "the
account service isn't connected yet" instead of pretending to work.

To use the backend, give its address when running or building:

    flutter run -d chrome --dart-define=API_BASE_URL=https://api.example.com

To open the app on one page (the homepage is underneath), use
`lib/main_search.dart`, `lib/main_ai_chat.dart` or `lib/main_login.dart`
with `-t`, or pick the page in VS Code's Run menu. On the web, addresses such
as `/#/hotels` or `/#/login` also open that page.

## Release builds

    flutter build web --wasm

Usually the fastest option, but not yet tested with this app. If Windows blocks Flutter's build tools
(`font-subset.exe`, `wasm-opt.exe`), use this instead. It needs Python with
fonttools (`pip install fonttools`):

    python tool/build_web.py

Serve `build/web` with gzip or Brotli compression and HTTP caching.
`flutter run` uses a debug build, which always starts much more slowly.

## Keeping it fast

- Use WebP images: about 2400 px wide for the hero, 1000 px for offer cards.
- List only the font weights you use in `pubspec.yaml`.
- The hero photo's path is also in `web/index.html`, for the loading screen.

## Where to change things

| What | Where |
| --- | --- |
| App name and homepage copy | `lib/core/constants/app_strings.dart` |
| Colours (light and dark) and typography | `lib/core/constants/app_colors.dart`, `lib/app/theme.dart`. Widgets read colours with `context.colors`, never fixed values, so they follow the theme. |
| App version shown in Settings | `appVersion` in `app_strings.dart` (keep in step with `pubspec.yaml`) |
| Images | Replace files in `lib/assets/`, paths in `lib/core/constants/app_assets.dart` |
| Sample data used without a backend | `lib/data/mock_data/` |
| Screens that are not built yet | `lib/app/routes.dart` |

The app name also appears in the Android manifest, `ios/Runner/Info.plist` and
`web/` (`index.html`, `manifest.json`).

## Connecting the backend

The requests and responses the backend should provide are in
[docs/API_CONTRACT.md](docs/API_CONTRACT.md). On the app's side:

| What | Where |
| --- | --- |
| Backend address, time limit | `lib/core/api/api_config.dart` |
| Requests, error handling | `lib/core/api/api_client.dart`, `api_exception.dart` |
| One class per backend area | `lib/data/repositories/` |
| Who is logged in | `lib/core/auth/auth_session.dart` |
| Theme and other device settings | `lib/core/settings/app_settings.dart` |
| Saved hotels (shared by every heart) | `lib/data/repositories/wishlist_store.dart` |
| Pages and how they connect | `lib/app/routes.dart` |

Pages never call the API directly: each gets what it needs from a repository
through `lib/app/routes.dart`, so pages can be tested with any data.

My bookings, Wishlist and Notifications need a logged-in user when a backend
is set; without one they show sample data. For the web build the backend
must allow `PUT` and `DELETE` in its CORS settings (see the contract,
Conventions).

## Photos

Sample photos are from Unsplash. Replace them with your own before launch.

The city photos (`city_*.webp`) are from Wikimedia Commons, all public domain or
CC0, so they can stay:

| City | Photo |
| --- | --- |
| Bangalore | [Vidhana Soudha](https://commons.wikimedia.org/wiki/File:Vidhana_Soudha,_14_February_2022.jpg) |
| Chennai | [Marina Beach](https://commons.wikimedia.org/wiki/File:Marina_Beach_cropped.jpg) |
| Coimbatore | [Valparai](https://commons.wikimedia.org/wiki/File:Valparai_7th_Haven_Tamilnadu.jpg) |
| Goa | [Arambol beach](https://commons.wikimedia.org/wiki/File:Arambol_beach_2009.jpg) |
| Hyderabad | [Charminar](https://commons.wikimedia.org/wiki/File:Charminar_February_2026.jpg) |
