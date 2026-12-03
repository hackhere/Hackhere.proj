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
          painter: _LogoPainter(onDark ? Colors.white : AppColors.primary),
        ),
        const SizedBox(width: 10),
        Text(
          AppStrings.appName,
          style: Theme.of(context).textTheme.headlineSmall
              ?.copyWith(color: onDark ? Colors.white : AppColors.ink),
        ),
      ],
    );
  }
}

class _LogoPainter extends CustomPainter {
  const _LogoPainter(this.color);

  final Color color;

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
      ..drawCircle(
        Offset(w / 2, h),
        w * 0.32,
        Paint()
          ..color = color == Colors.white
              ? AppColors.accent
              : AppColors.accentLight,
      )
      ..restore();
  }

  @override
  bool shouldRepaint(_LogoPainter oldDelegate) => oldDelegate.color != color;
}
