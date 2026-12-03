import 'package:material_ui/material_ui.dart';

abstract final class Breakpoints {
  static const double tablet = 700;
  static const double desktop = 1080;

  /// Width from which every navigation item fits on one line.
  static const double fullNavigation = 1180;
}

extension ResponsiveContext on BuildContext {
  double get screenWidth => MediaQuery.sizeOf(this).width;
  bool get isMobile => screenWidth < Breakpoints.tablet;
  bool get isDesktop => screenWidth >= Breakpoints.desktop;

  /// Horizontal page margin.
  double get gutter => isMobile ? 20 : (isDesktop ? 48 : 32);
}
