import 'package:material_ui/material_ui.dart';

import 'ai_style.dart';

/// Message box and send button at the bottom of the chat.
class ChatInputBar extends StatefulWidget {
  const ChatInputBar({
    super.key,
    required this.enabled,
    required this.onSend,
    this.footnote,
    this.hintText = 'Ask about hotels, places or budgets',
  });

  /// False while waiting for a reply; typing is still allowed.
  final bool enabled;
  final ValueChanged<String> onSend;
  final String? footnote;
  final String hintText;

  @override
  State<ChatInputBar> createState() => _ChatInputBarState();
}

class _ChatInputBarState extends State<ChatInputBar> {
  final _controller = TextEditingController();
  final _focus = FocusNode();

  @override
  void initState() {
    super.initState();
    // Enables the send button once something is typed, and lights the edge
    // while typing.
    _controller.addListener(() => setState(() {}));
    _focus.addListener(() => setState(() {}));
  }

  @override
  void dispose() {
    _controller.dispose();
    _focus.dispose();
    super.dispose();
  }

  bool get _canSend => widget.enabled && _controller.text.trim().isNotEmpty;

  void _send() {
    if (!_canSend) return;
    widget.onSend(_controller.text);
    _controller.clear();
    _focus.requestFocus();
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final lit = _focus.hasFocus;
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 10, 16, 12),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          // The edge: a neon gradient while typing, faint glass otherwise.
          AnimatedContainer(
            duration: const Duration(milliseconds: 250),
            padding: const EdgeInsets.all(1.5),
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(30),
              gradient: lit
                  ? AiStyle.neon
                  : const LinearGradient(colors: [AiStyle.edge, AiStyle.edge]),
              boxShadow: lit ? AiStyle.glow(AiStyle.violet, blur: 22) : null,
            ),
            child: GlassPanel(
              radius: BorderRadius.circular(28.5),
              color: const Color(0xE60A0E26),
              border: Border.all(color: Colors.transparent, width: 0),
              padding: const EdgeInsets.fromLTRB(18, 4, 6, 4),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.end,
                children: [
                  Expanded(
                    child: Padding(
                      padding: const EdgeInsets.symmetric(vertical: 10),
                      child: TextField(
                        controller: _controller,
                        focusNode: _focus,
                        minLines: 1,
                        maxLines: 4,
                        // Enter sends; long messages still wrap.
                        textInputAction: TextInputAction.send,
                        textCapitalization: TextCapitalization.sentences,
                        onSubmitted: (_) => _send(),
                        // Keeps the keyboard open after sending.
                        onEditingComplete: () {},
                        cursorColor: AiStyle.cyan,
                        style: text.bodyMedium?.copyWith(color: AiStyle.text),
                        decoration: InputDecoration(
                          isCollapsed: true,
                          contentPadding: EdgeInsets.zero,
                          filled: false,
                          border: InputBorder.none,
                          enabledBorder: InputBorder.none,
                          focusedBorder: InputBorder.none,
                          hintText: widget.hintText,
                          hintStyle: text.bodyMedium?.copyWith(
                            color: AiStyle.muted,
                          ),
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(width: 8),
                  _SendButton(enabled: _canSend, onPressed: _send),
                ],
              ),
            ),
          ),
          if (widget.footnote != null) ...[
            const SizedBox(height: 8),
            Text(
              widget.footnote!,
              style: text.bodySmall?.copyWith(
                color: AiStyle.muted,
                fontSize: 12,
              ),
              textAlign: TextAlign.center,
            ),
          ],
        ],
      ),
    );
  }
}

class _SendButton extends StatelessWidget {
  const _SendButton({required this.enabled, required this.onPressed});

  /// Only how it looks: [onPressed] checks there's something to send.
  final bool enabled;
  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) {
    final on = enabled;
    return Tooltip(
      message: 'Send',
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 200),
        width: 44,
        height: 44,
        decoration: BoxDecoration(
          shape: BoxShape.circle,
          gradient: on ? AiStyle.neon : null,
          color: on ? null : AiStyle.glassHigh,
          boxShadow: on ? AiStyle.glow(AiStyle.cyan, blur: 16) : null,
        ),
        child: Material(
          type: MaterialType.transparency,
          shape: const CircleBorder(),
          clipBehavior: Clip.antiAlias,
          child: InkWell(
            onTap: onPressed,
            child: Icon(
              Icons.arrow_upward_rounded,
              color: on ? Colors.white : AiStyle.muted,
              semanticLabel: 'Send',
            ),
          ),
        ),
      ),
    );
  }
}
