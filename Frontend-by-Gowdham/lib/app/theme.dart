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

  /// Keeps white text readable over photos.
  static const List<Shadow> photoTextShadows = [
    Shadow(color: Color(0x99000000), blurRadius: 4, offset: Offset(0, 1)),
    Shadow(color: Color(0x80000000), blurRadius: 18),
  ];

  static final ThemeData light = _build(AppColors.light, Brightness.light);
  static final ThemeData dark = _build(AppColors.dark, Brightness.dark);

  static ThemeData _build(AppColors c, Brightness brightness) {
    final isDark = brightness == Brightness.dark;
    final scheme = ColorScheme.fromSeed(
      seedColor: AppColors.deepBlue,
      brightness: brightness,
      primary: c.primary,
      onPrimary: isDark ? AppColors.deepBlue : Colors.white,
      secondary: c.accent,
      onSecondary: c.ink,
      surface: c.surface,
      onSurface: c.ink,
      onSurfaceVariant: c.textMuted,
      outline: c.line,
      outlineVariant: c.line,
      error: c.error,
    );

    return ThemeData(
      useMaterial3: true,
      brightness: brightness,
      colorScheme: scheme,
      extensions: [c],
      dividerColor: c.line,
      canvasColor: c.surface,
      scaffoldBackgroundColor: c.surface,
      fontFamily: 'Figtree',
      textTheme: _textTheme(c),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: c.surface,
        hoverColor: Colors.transparent,
        errorMaxLines: 2,
        contentPadding: const EdgeInsets.symmetric(
          horizontal: 16,
          vertical: 18,
        ),
        prefixIconColor: c.textMuted,
        suffixIconColor: c.textMuted,
        border: _inputBorder(c.line),
        enabledBorder: _inputBorder(c.line),
        focusedBorder: _inputBorder(c.primary),
        errorBorder: _inputBorder(c.error),
        focusedErrorBorder: _inputBorder(c.error),
      ),
      navigationBarTheme: NavigationBarThemeData(
        height: 68,
        backgroundColor: c.surface,
        surfaceTintColor: Colors.transparent,
        indicatorColor: c.tint,
        iconTheme: WidgetStateProperty.resolveWith(
          (states) => IconThemeData(
            color: states.contains(WidgetState.selected)
                ? c.primary
                : c.textMuted,
          ),
        ),
        labelTextStyle: WidgetStateProperty.resolveWith(
          (states) => TextStyle(
            fontFamily: 'Figtree',
            fontSize: 13,
            fontWeight: states.contains(WidgetState.selected)
                ? FontWeight.w600
                : FontWeight.w500,
            color: states.contains(WidgetState.selected)
                ? c.primary
                : c.textMuted,
          ),
        ),
      ),
      snackBarTheme: SnackBarThemeData(
        behavior: SnackBarBehavior.floating,
        backgroundColor: c.primaryFill,
        contentTextStyle: const TextStyle(
          fontFamily: 'Figtree',
          fontSize: 16,
          color: Colors.white,
        ),
        actionTextColor: AppColors.skyBlue,
      ),
    );
  }

  static OutlineInputBorder _inputBorder(Color color) => OutlineInputBorder(
    borderRadius: BorderRadius.circular(radiusSmall),
    borderSide: BorderSide(color: color, width: 1.5),
  );

  static TextTheme _textTheme(AppColors c) {
    TextStyle display(double size, double height) => TextStyle(
      fontFamily: 'BricolageGrotesque',
      fontSize: size,
      height: height,
      fontWeight: FontWeight.w700,
      letterSpacing: -size * 0.02,
      color: c.ink,
    );
    TextStyle body(double size, FontWeight weight, [double height = 1.5]) =>
        TextStyle(
          fontFamily: 'Figtree',
          fontSize: size,
          height: height,
          fontWeight: weight,
          letterSpacing: 0,
          color: c.ink,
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
