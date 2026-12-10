import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import 'ai_style.dart';

/// The assistant: a glowing orb with a neon ring, which spins while [active]
/// (the assistant is thinking).
class AssistantAvatar extends StatefulWidget {
  const AssistantAvatar({super.key, this.size = 32, this.active = false});

  final double size;
  final bool active;

  @override
  State<AssistantAvatar> createState() => _AssistantAvatarState();
}

class _AssistantAvatarState extends State<AssistantAvatar>
    with SingleTickerProviderStateMixin {
  late final _spin = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 1600),
  );

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _update();
  }

  @override
  void didUpdateWidget(AssistantAvatar old) {
    super.didUpdateWidget(old);
    _update();
  }

  void _update() {
    if (widget.active && !MediaQuery.disableAnimationsOf(context)) {
      if (!_spin.isAnimating) _spin.repeat();
    } else if (_spin.isAnimating) {
      // Finishes the turn, then rests.
      _spin.forward();
    }
  }

  @override
  void dispose() {
    _spin.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final size = widget.size;
    final ring = (size * 0.07).clamp(1.5, 4.0);
    return SizedBox.square(
      dimension: size,
      child: Stack(
        alignment: Alignment.center,
        children: [
          AnimatedBuilder(
            animation: _spin,
            builder: (_, child) => Transform.rotate(
              angle: _spin.value * 2 * math.pi,
              child: child,
            ),
            child: Container(
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                gradient: AiStyle.neonSweep,
                boxShadow: AiStyle.glow(AiStyle.violet, blur: size * 0.5),
              ),
            ),
          ),
          Container(
            margin: EdgeInsets.all(ring),
            decoration: const BoxDecoration(
              shape: BoxShape.circle,
              gradient: RadialGradient(
                colors: [AiStyle.spaceHigh, AiStyle.space],
                center: Alignment(-0.3, -0.4),
              ),
            ),
          ),
          ShaderMask(
            blendMode: BlendMode.srcIn,
            shaderCallback: AiStyle.neon.createShader,
            child: Icon(Icons.auto_awesome_rounded, size: size * 0.48),
          ),
        ],
      ),
    );
  }
}
