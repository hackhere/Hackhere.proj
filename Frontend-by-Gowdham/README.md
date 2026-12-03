# Nivasa: hotel booking frontend (Flutter)

Homepage only. All data is local sample data; there is no backend.

## Run

    flutter pub get
    flutter run -d chrome

## Release builds

    flutter build web --wasm

Usually the fastest option, but not yet tested with this app. If Windows blocks Flutter's build tools
(`font-subset.exe`, `wasm-opt.exe`), use this instead. It needs Python with
fonttools (`pip install fonttools`):

    python tool/build_web.py

Serve `build/web` with gzip or Brotli compression and HTTP caching.
`flutter run` uses a debug build, which always starts much more slowly.

## Keeping it fast

- Use WebP images: about 2400 px wide for the hero, 1000 px for hotel cards.
- Wrap heavy content below the fold in `LazyMount`.
- List only the font weights you use in `pubspec.yaml`.
- The hero photo's path is also in `web/index.html`, for the loading screen.

## Where to change things

| What | Where |
| --- | --- |
| App name and homepage copy | `lib/core/constants/app_strings.dart` |
| Colours and typography | `lib/core/constants/app_colors.dart`, `lib/app/theme.dart` |
| Images | Replace files in `lib/assets/`, paths in `lib/core/constants/app_assets.dart` |
| Sample hotels and assistant answers | `lib/data/mock_data/` |
| Screens that are not built yet | `lib/app/routes.dart` |

The app name also appears in the Android manifest, `ios/Runner/Info.plist` and
`web/` (`index.html`, `manifest.json`).

## Connecting the backend

- `HomeScreen` passes `HotelData.featured` to `FeaturedHotelsSection`. Swap that
  for fetched `Hotel` objects; `Hotel.image` accepts URLs.
- Search produces a `HotelSearchCriteria`, passed to `AppRoutes.searchResults` as
  the route argument. `preferredLocation` is the user's free text, or null.
- Destination suggestions come from `HotelData.destinations`.
- `AssistantData.replyTo` supplies the canned assistant answers.

## 3D model

`lib/assets/models/homepage_hotel_3d_model.glb` is shown by `HotelModelViewer`.
Its licence (CC BY 4.0, ODbL) requires the credit under the model. If you swap the
model, update `threeDModelCredit` in `app_strings.dart` to match the new licence.

## 360 room photo

`lib/assets/panoramas/hotel_room_360.webp` is shown by `PanoramaViewer`. It was
converted from a 1000 x 500 EXR and upscaled, so it looks soft. Replace it with any
2:1 equirectangular WebP under the same name; 4096 x 2048 is a good size.

## Photos

Sample photos are from Unsplash. Replace them with your own before launch.
