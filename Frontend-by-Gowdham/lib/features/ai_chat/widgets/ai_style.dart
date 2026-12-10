import 'dart:ui' show ImageFilter;

import 'package:material_ui/material_ui.dart';

/// The AI page's own look: a deep-space background with neon cyan, violet and
/// magenta, and frosted glass panels. It stays dark in the light theme too.
abstract final class AiStyle {
  static const space = Color(0xFF050714);
  static const spaceHigh = Color(0xFF0B1030);
  static const cyan = Color(0xFF22D3EE);
  static const violet = Color(0xFF8B5CF6);
  static const magenta = Color(0xFFE879F9);
  static const text = Color(0xFFE8EBFA);
  static const muted = Color(0xFF8E96BC);
  static const glass = Color(0x14FFFFFF);
  static const glassHigh = Color(0x22FFFFFF);
  static const edge = Color(0x26FFFFFF);
  static const danger = Color(0xFFFF6B8B);

  static const neon = LinearGradient(
    colors: [cyan, violet, magenta],
    begin: Alignment.topLeft,
    end: Alignment.bottomRight,
  );

  static const neonSweep = SweepGradient(colors: [cyan, violet, magenta, cyan]);

  /// A soft coloured glow around something.
  static List<BoxShadow> glow(Color color, {double blur = 24}) => [
    BoxShadow(color: color.withValues(alpha: 0.35), blurRadius: blur),
  ];

  /// Small capitals for labels, with wide letter spacing.
  static TextStyle? label(BuildContext context) => Theme.of(context)
      .textTheme
      .labelSmall
      ?.copyWith(color: muted, letterSpacing: 1.6, fontWeight: FontWeight.w600);
}

/// Frosted glass: blurs what's behind it, with a faint edge.
class GlassPanel extends StatelessWidget {
  const GlassPanel({
    super.key,
    required this.child,
    this.radius = const BorderRadius.all(Radius.circular(20)),
    this.padding,
    this.color = AiStyle.glass,
    this.border,
  });

  final Widget child;
  final BorderRadius radius;
  final EdgeInsetsGeometry? padding;
  final Color color;
  final BoxBorder? border;

  @override
  Widget build(BuildContext context) => ClipRRect(
    borderRadius: radius,
    child: BackdropFilter(
      filter: ImageFilter.blur(sigmaX: 14, sigmaY: 14),
      child: DecoratedBox(
        decoration: BoxDecoration(
          color: color,
          borderRadius: radius,
          border: border ?? Border.all(color: AiStyle.edge),
        ),
        child: Padding(padding: padding ?? EdgeInsets.zero, child: child),
      ),
    ),
  );
}

/// Text filled with the neon gradient.
class NeonText extends StatelessWidget {
  const NeonText(this.text, {super.key, this.style, this.textAlign});

  final String text;
  final TextStyle? style;
  final TextAlign? textAlign;

  @override
  Widget build(BuildContext context) => ShaderMask(
    blendMode: BlendMode.srcIn,
    shaderCallback: AiStyle.neon.createShader,
    child: Text(text, style: style, textAlign: textAlign),
  );
}
