import 'package:material_ui/material_ui.dart';

/// Blue brand palette, plus the neutrals derived from it.
abstract final class AppColors {
  // Brand palette.

  /// Main buttons, selected states and dark sections. Pair with white text.
  static const primary = Color(0xFF0D47A1);

  /// Icons and underlines on light backgrounds. Too light for white text.
  static const accent = Color(0xFF2196F3);

  /// Accents and buttons on dark backgrounds. Pair with [primary] text.
  static const accentLight = Color(0xFF90CAF9);

  /// Section backgrounds, and secondary text on [primary].
  static const tint = Color(0xFFE3F2FD);

  // Supporting neutrals.

  /// Headings and body text.
  static const ink = Color(0xFF0A2347);
  static const textMuted = Color(0xFF475D7A);

  /// Raised areas and dividers on [primary].
  static const primaryRaised = Color(0xFF1A57B5);
  static const surface = Color(0xFFFFFFFF);
  static const mist = Color(0xFFF3F8FE);
  static const line = Color(0xFFCBDDF0);

  static const error = Color(0xFFB3261E);
  static const favourite = Color(0xFFD2493A);
}
