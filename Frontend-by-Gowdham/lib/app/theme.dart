import 'package:material_ui/material_ui.dart';

import '../core/constants/app_colors.dart';

abstract final class AppTheme {
  static const double radiusSmall = 12;
  static const double radiusLarge = 20;

  static const List<BoxShadow> softShadow = [
    BoxShadow(color: Color(0x140D47A1), blurRadius: 24, offset: Offset(0, 8)),
  ];
  static const List<BoxShadow> raisedShadow = [
    BoxShadow(color: Color(0x290D47A1), blurRadius: 40, offset: Offset(0, 16)),
  ];

  static final ThemeData light = _build();

  static ThemeData _build() {
    final scheme = ColorScheme.fromSeed(
      seedColor: AppColors.primary,
      primary: AppColors.primary,
      onPrimary: Colors.white,
      secondary: AppColors.accent,
      onSecondary: AppColors.ink,
      surface: AppColors.surface,
      onSurface: AppColors.ink,
      outline: AppColors.line,
      error: AppColors.error,
    );

    return ThemeData(
      useMaterial3: true,
      colorScheme: scheme,
      scaffoldBackgroundColor: AppColors.surface,
      fontFamily: 'Figtree',
      textTheme: _textTheme(),
      snackBarTheme: const SnackBarThemeData(
        behavior: SnackBarBehavior.floating,
        backgroundColor: AppColors.primary,
      ),
      chipTheme: const ChipThemeData(
        backgroundColor: AppColors.surface,
        selectedColor: AppColors.primary,
        checkmarkColor: Colors.white,
        side: BorderSide(color: AppColors.line),
        shape: StadiumBorder(),
        padding: EdgeInsets.symmetric(horizontal: 10, vertical: 10),
      ),
    );
  }

  static TextTheme _textTheme() {
    TextStyle display(double size, double height) => TextStyle(
      fontFamily: 'BricolageGrotesque',
      fontSize: size,
      height: height,
      fontWeight: FontWeight.w700,
      letterSpacing: -size * 0.02,
      color: AppColors.ink,
    );
    TextStyle body(double size, FontWeight weight, [double height = 1.5]) =>
        TextStyle(
          fontFamily: 'Figtree',
          fontSize: size,
          height: height,
          fontWeight: weight,
          letterSpacing: 0,
          color: AppColors.ink,
        );

    return TextTheme(
      displayLarge: display(68, 1.04),
      displayMedium: display(52, 1.06),
      displaySmall: display(40, 1.1),
      headlineLarge: display(44, 1.1),
      headlineMedium: display(32, 1.15),
      headlineSmall: display(24, 1.2),
      titleLarge: display(20, 1.25),
      titleMedium: body(17, FontWeight.w600, 1.35),
      titleSmall: body(15, FontWeight.w600, 1.35),
      bodyLarge: body(18, FontWeight.w400, 1.55),
      bodyMedium: body(16, FontWeight.w400),
      bodySmall: body(14, FontWeight.w400, 1.45),
      labelLarge: body(16, FontWeight.w600, 1.25),
      labelMedium: body(14, FontWeight.w600, 1.25),
      labelSmall: body(13, FontWeight.w500, 1.25),
    );
  }
}
