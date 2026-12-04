import 'package:material_ui/material_ui.dart';

/// Blue brand palette, plus the neutrals derived from it, in a light and a
/// dark version. Pages read the current one with `context.colors`, so they
/// follow the theme the user picked in Settings.
@immutable
class AppColors extends ThemeExtension<AppColors> {
  const AppColors({
    required this.primary,
    required this.primaryFill,
    required this.accent,
    required this.accentLight,
    required this.tint,
    required this.ink,
    required this.textMuted,
    required this.surface,
    required this.mist,
    required this.line,
    required this.error,
    required this.errorTint,
    required this.notice,
    required this.noticeLine,
  });

  /// Brand colours that look the same in both themes, for the logo and the
  /// light-blue button.
  static const deepBlue = Color(0xFF0D47A1);
  static const skyBlue = Color(0xFF90CAF9);

  static const light = AppColors(
    primary: deepBlue,
    primaryFill: deepBlue,
    accent: Color(0xFF2196F3),
    accentLight: skyBlue,
    tint: Color(0xFFE3F2FD),
    ink: Color(0xFF0A2347),
    textMuted: Color(0xFF475D7A),
    surface: Color(0xFFFFFFFF),
    mist: Color(0xFFF3F8FE),
    line: Color(0xFFCBDDF0),
    error: Color(0xFFB3261E),
    errorTint: Color(0xFFFCE8E6),
    notice: Color(0xFFFFF4DB),
    noticeLine: Color(0xFFF0D9A4),
  );

  static const dark = AppColors(
    primary: Color(0xFF8AB8F5),
    primaryFill: Color(0xFF1F5FBF),
    accent: Color(0xFF64B5F6),
    accentLight: skyBlue,
    tint: Color(0xFF18304F),
    ink: Color(0xFFE4ECF6),
    textMuted: Color(0xFFA6B6CC),
    surface: Color(0xFF121C2B),
    mist: Color(0xFF0A121E),
    line: Color(0xFF2B3D57),
    error: Color(0xFFF2B8B5),
    errorTint: Color(0xFF4A1F1C),
    notice: Color(0xFF3A3018),
    noticeLine: Color(0xFF6B5A2E),
  );

  /// Text, icons and selected states on [surface], [mist] and [tint].
  final Color primary;

  /// Buttons, badges and dark sections. Pair with white text.
  final Color primaryFill;

  /// Icons and underlines.
  final Color accent;

  /// Accents on [primaryFill].
  final Color accentLight;

  /// Section backgrounds and selected items. Pair with [primary].
  final Color tint;

  /// Headings and body text.
  final Color ink;
  final Color textMuted;

  /// Cards, bars and fields.
  final Color surface;

  /// Page backgrounds.
  final Color mist;
  final Color line;
  final Color error;

  /// Background behind [error] text, such as a Cancelled chip.
  final Color errorTint;

  /// The "sample data" notice.
  final Color notice;
  final Color noticeLine;

  @override
  AppColors copyWith() => this;

  @override
  AppColors lerp(AppColors? other, double t) {
    if (other == null) return this;
    Color mix(Color a, Color b) => Color.lerp(a, b, t)!;
    return AppColors(
      primary: mix(primary, other.primary),
      primaryFill: mix(primaryFill, other.primaryFill),
      accent: mix(accent, other.accent),
      accentLight: mix(accentLight, other.accentLight),
      tint: mix(tint, other.tint),
      ink: mix(ink, other.ink),
      textMuted: mix(textMuted, other.textMuted),
      surface: mix(surface, other.surface),
      mist: mix(mist, other.mist),
      line: mix(line, other.line),
      error: mix(error, other.error),
      errorTint: mix(errorTint, other.errorTint),
      notice: mix(notice, other.notice),
      noticeLine: mix(noticeLine, other.noticeLine),
    );
  }
}

extension AppColorsContext on BuildContext {
  /// The palette of the current theme, light or dark.
  AppColors get colors => Theme.of(this).extension<AppColors>()!;
}
