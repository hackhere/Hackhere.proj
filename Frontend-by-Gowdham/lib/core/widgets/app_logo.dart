import 'package:material_ui/material_ui.dart';

import '../constants/app_colors.dart';
import '../constants/app_strings.dart';

/// Brand mark (an arched doorway with the sun in it) and app name.
class AppLogo extends StatelessWidget {
  const AppLogo({super.key, this.onDark = false});

  final bool onDark;

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        CustomPaint(
          size: const Size(24, 30),
          painter: onDark
              ? _LogoPainter(Colors.white, AppColors.light.accent)
              : _LogoPainter(
                  context.colors.primary,
                  Theme.of(context).brightness == Brightness.dark
                      ? context.colors.primaryFill
                      : AppColors.skyBlue,
                ),
        ),
        const SizedBox(width: 10),
        // Shrinks to "Travel Ve…" rather than overflowing on narrow phones
        // with large text.
        Flexible(
          child: Text(
            AppStrings.appName,
            maxLines: 1,
            softWrap: false,
            overflow: TextOverflow.ellipsis,
            style: Theme.of(context).textTheme.headlineSmall
                ?.copyWith(color: onDark ? Colors.white : context.colors.ink),
          ),
        ),
      ],
    );
  }
}

class _LogoPainter extends CustomPainter {
  const _LogoPainter(this.color, this.sun);

  final Color color;
  final Color sun;

  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width, h = size.height;
    final arch = Path()
      ..moveTo(0, h)
      ..lineTo(0, w / 2)
      ..arcToPoint(Offset(w, w / 2), radius: Radius.circular(w / 2))
      ..lineTo(w, h)
      ..close();
    canvas
      ..drawPath(arch, Paint()..color = color)
      ..save()
      ..clipPath(arch)
      ..drawCircle(Offset(w / 2, h), w * 0.32, Paint()..color = sun)
      ..restore();
  }

  @override
  bool shouldRepaint(_LogoPainter oldDelegate) =>
      oldDelegate.color != color || oldDelegate.sun != sun;
}
