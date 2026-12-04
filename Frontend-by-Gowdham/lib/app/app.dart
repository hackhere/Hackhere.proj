import 'dart:ui';

import 'package:material_ui/material_ui.dart';

import '../core/constants/app_strings.dart';
import '../core/settings/app_settings.dart';
import 'app_services.dart';
import 'routes.dart';
import 'theme.dart';

/// Reads the saved settings, then starts the app, so it opens in the theme
/// the user picked without flashing the other one first.
Future<void> startApp({String? initialRoute}) async {
  WidgetsFlutterBinding.ensureInitialized();
  final settings = await AppSettings.load();
  runApp(HotelBookingApp(initialRoute: initialRoute, settings: settings));
}

class HotelBookingApp extends StatefulWidget {
  const HotelBookingApp({super.key, this.initialRoute, this.settings});

  /// A page to open first, above the homepage (for the preview entry points
  /// in `lib/main_*.dart`). Null follows the platform, such as the address in
  /// the browser.
  final String? initialRoute;

  /// Saved device settings, read before the app starts (see `main.dart`).
  final AppSettings? settings;

  @override
  State<HotelBookingApp> createState() => _HotelBookingAppState();
}

class _HotelBookingAppState extends State<HotelBookingApp> {
  late final _services = AppServices.fromConfig(settings: widget.settings);

  @override
  void dispose() {
    _services.session.dispose();
    _services.settings.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AppScope(
      services: _services,
      child: ListenableBuilder(
        listenable: _services.settings,
        builder: (context, _) => MaterialApp(
          title: AppStrings.appName,
          debugShowCheckedModeBanner: false,
          theme: AppTheme.light,
          darkTheme: AppTheme.dark,
          themeMode: _services.settings.themeMode,
          scrollBehavior: const _AppScrollBehavior(),
          initialRoute: widget.initialRoute,
          onGenerateRoute: AppRoutes.onGenerateRoute,
        ),
      ),
    );
  }
}

/// Lets the offers carousel be dragged with a mouse as well as by touch.
class _AppScrollBehavior extends MaterialScrollBehavior {
  const _AppScrollBehavior();

  @override
  Set<PointerDeviceKind> get dragDevices => {
    ...super.dragDevices,
    PointerDeviceKind.mouse,
  };
}
