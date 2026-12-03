import 'package:material_ui/material_ui.dart';

import '../utils/responsive.dart';

/// Full-width background with centred, width-limited content.
class SectionContainer extends StatelessWidget {
  const SectionContainer({
    super.key,
    required this.child,
    this.color,
    this.padding,
  });

  static const double maxWidth = 1240;

  final Widget child;
  final Color? color;

  /// Vertical padding; defaults to the standard section rhythm.
  final EdgeInsets? padding;

  @override
  Widget build(BuildContext context) {
    final vertical =
        padding ?? EdgeInsets.symmetric(vertical: context.isMobile ? 64 : 104);
    return Container(
      width: double.infinity,
      color: color,
      padding: vertical.add(EdgeInsets.symmetric(horizontal: context.gutter)),
      child: Center(
        heightFactor: 1,
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: maxWidth),
          child: SizedBox(width: double.infinity, child: child),
        ),
      ),
    );
  }
}
