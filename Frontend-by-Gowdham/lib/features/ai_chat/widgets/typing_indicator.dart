import 'package:material_ui/material_ui.dart';

import 'ai_style.dart';
import 'assistant_avatar.dart';

/// Three pulsing dots while the assistant is answering.
class TypingIndicator extends StatefulWidget {
  const TypingIndicator({super.key});

  @override
  State<TypingIndicator> createState() => _TypingIndicatorState();
}

class _TypingIndicatorState extends State<TypingIndicator>
    with SingleTickerProviderStateMixin {
  late final _controller = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 1200),
  );

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (MediaQuery.disableAnimationsOf(context)) {
      _controller.stop();
    } else if (!_controller.isAnimating) {
      _controller.repeat();
    }
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  /// Each dot is brightest a third of a cycle after the one before it.
  double _opacity(int dot) {
    final phase = (_controller.value - dot / 3) % 1;
    return 0.3 + 0.7 * (1 - (phase * 2 - 1).abs());
  }

  @override
  Widget build(BuildContext context) {
    return Semantics(
      label: 'The assistant is typing',
      child: Row(
        children: [
          const AssistantAvatar(active: true),
          const SizedBox(width: 10),
          GlassPanel(
            radius: const BorderRadius.only(
              topLeft: Radius.circular(20),
              topRight: Radius.circular(20),
              bottomRight: Radius.circular(20),
              bottomLeft: Radius.circular(6),
            ),
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
            child: AnimatedBuilder(
              animation: _controller,
              builder: (_, _) => Row(
                spacing: 6,
                children: [
                  for (var dot = 0; dot < 3; dot++)
                    Opacity(
                      opacity: _opacity(dot),
                      child: Container(
                        width: 8,
                        height: 8,
                        decoration: BoxDecoration(
                          color: const [
                            AiStyle.cyan,
                            AiStyle.violet,
                            AiStyle.magenta,
                          ][dot],
                          shape: BoxShape.circle,
                          boxShadow: AiStyle.glow(AiStyle.violet, blur: 8),
                        ),
                      ),
                    ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}
