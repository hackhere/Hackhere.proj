import 'package:hotel_booking/app/app_services.dart';
import 'package:hotel_booking/app/theme.dart';
import 'package:material_ui/material_ui.dart';

/// A page inside the app's theme and services (no backend: sample data).
Widget testApp(Widget home, {AppServices? services, bool dark = false}) =>
    AppScope(
      services: services ?? AppServices(),
      child: MaterialApp(
        theme: AppTheme.light,
        darkTheme: AppTheme.dark,
        themeMode: dark ? ThemeMode.dark : ThemeMode.light,
        home: home,
      ),
    );
