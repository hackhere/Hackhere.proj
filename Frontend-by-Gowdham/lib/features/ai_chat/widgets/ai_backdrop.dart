import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import 'ai_style.dart';

/// Deep space behind the chat: a faint grid and three glowing nebulas. The
/// nebulas drift to new places whenever [seed] changes (each new message), and
/// rest in between, so the page never animates forever.
class AiBackdrop extends StatelessWidget {
  const AiBackdrop({super.key, required this.seed, required this.child});

  final int seed;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    final still = MediaQuery.disableAnimationsOf(context);
    return DecoratedBox(
      decoration: const BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: [AiStyle.space, AiStyle.spaceHigh, AiStyle.space],
        ),
      ),
      child: Stack(
        fit: StackFit.expand,
        children: [
          TweenAnimationBuilder<double>(
            tween: Tween(end: seed.toDouble()),
            duration: still ? Duration.zero : const Duration(seconds: 3),
            curve: Curves.easeInOutCubic,
            builder: (_, phase, _) =>
                CustomPaint(painter: _NebulaPainter(phase), willChange: true),
          ),
          const CustomPaint(painter: _GridPainter()),
          child,
        ],
      ),
    );
  }
}

class _NebulaPainter extends CustomPainter {
  const _NebulaPainter(this.phase);

  final double phase;

  @override
  void paint(Canvas canvas, Size size) {
    void glow(Color color, double dx, double dy, double radius, double speed) {
      final angle = phase * speed;
      final centre = Offset(
        size.width * (dx + 0.12 * math.cos(angle)),
        size.height * (dy + 0.08 * math.sin(angle)),
      );
      final r = size.shortestSide * radius;
      canvas.drawCircle(
        centre,
        r,
        Paint()
          ..shader = RadialGradient(
            colors: [color.withValues(alpha: 0.28), color.withValues(alpha: 0)],
          ).createShader(Rect.fromCircle(center: centre, radius: r)),
      );
    }

    glow(AiStyle.violet, 0.15, 0.18, 0.9, 0.9);
    glow(AiStyle.cyan, 0.9, 0.45, 0.75, 1.3);
    glow(AiStyle.magenta, 0.35, 0.92, 0.7, 0.7);
  }

  @override
  bool shouldRepaint(_NebulaPainter old) => old.phase != phase;
}

/// Thin lines every 36 pixels, fading out towards the bottom.
class _GridPainter extends CustomPainter {
  const _GridPainter();

  @override
  void paint(Canvas canvas, Size size) {
    const step = 36.0;
    final paint = Paint()
      ..strokeWidth = 1
      ..shader = LinearGradient(
        begin: Alignment.topCenter,
        end: Alignment.bottomCenter,
        colors: [
          Colors.white.withValues(alpha: 0.05),
          Colors.white.withValues(alpha: 0.0),
        ],
      ).createShader(Offset.zero & size);
    for (var x = 0.0; x < size.width; x += step) {
      canvas.drawLine(Offset(x, 0), Offset(x, size.height), paint);
    }
    for (var y = 0.0; y < size.height; y += step) {
      canvas.drawLine(Offset(0, y), Offset(size.width, y), paint);
    }
  }

  @override
  bool shouldRepaint(_GridPainter old) => false;
}
