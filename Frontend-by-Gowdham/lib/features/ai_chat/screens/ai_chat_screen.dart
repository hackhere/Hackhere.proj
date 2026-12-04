import 'package:material_ui/material_ui.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/widgets/app_bottom_nav.dart';
import '../../../core/widgets/app_menu_drawer.dart';
import '../../../core/constants/app_strings.dart';
import '../../../core/utils/responsive.dart';
import '../../../data/models/chat_message.dart';
import '../../../data/models/hotel_suggestion.dart';
import '../widgets/assistant_avatar.dart';
import '../widgets/chat_empty_state.dart';
import '../widgets/chat_input_bar.dart';
import '../widgets/chat_message_bubble.dart';
import '../widgets/typing_indicator.dart';

/// AI chat page. It shows the conversation; whoever shows it supplies the
/// answers through [onAsk].
class AiChatScreen extends StatefulWidget {
  const AiChatScreen({
    super.key,
    required this.onAsk,
    required this.onViewHotel,
    this.suggestedPrompts = const [],
    this.footnote,
    required this.onHome,
    required this.onSearch,
    required this.onOpenPage,
  });

  /// Gets the assistant's answer. Receives the whole conversation, ending with
  /// the user's latest message. Throw to show the user an error.
  final Future<ChatMessage> Function(List<ChatMessage> conversation) onAsk;
  final ValueChanged<HotelSuggestion> onViewHotel;

  /// Shown as tappable chips before the first message.
  final List<String> suggestedPrompts;

  /// Small print under the message box.
  final String? footnote;

  /// Home and Search in the bottom bar (Home also in the menu).
  final VoidCallback onHome;
  final VoidCallback onSearch;

  /// Called with the route of a page picked from the menu.
  final ValueChanged<String> onOpenPage;

  @override
  State<AiChatScreen> createState() => _AiChatScreenState();
}

class _AiChatScreenState extends State<AiChatScreen> {
  final _messages = <ChatMessage>[];
  bool _waiting = false;
  bool _failed = false;

  Future<void> _send(String text) async {
    final message = text.trim();
    if (message.isEmpty || _waiting) return;
    setState(() => _messages.add(ChatMessage.user(message)));
    await _fetchReply();
  }

  Future<void> _fetchReply() async {
    setState(() {
      _waiting = true;
      _failed = false;
    });
    try {
      final reply = await widget.onAsk(List.unmodifiable(_messages));
      if (mounted) setState(() => _messages.add(reply));
    } catch (_) {
      if (mounted) setState(() => _failed = true);
    } finally {
      if (mounted) setState(() => _waiting = false);
    }
  }

  void _startNewChat() => setState(() {
    _messages.clear();
    _failed = false;
  });

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final empty = _messages.isEmpty && !_waiting;

    // Newest first: the list is reversed so it stays pinned to the bottom.
    final items = <Widget>[
      if (_waiting) const TypingIndicator(),
      if (_failed) _ErrorRow(onRetry: _fetchReply),
      for (final message in _messages.reversed)
        ChatMessageBubble(message: message, onViewHotel: widget.onViewHotel),
    ];

    return Scaffold(
      backgroundColor: context.colors.mist,
      appBar: AppBar(
        backgroundColor: context.colors.surface,
        surfaceTintColor: Colors.transparent,
        shape: Border(bottom: BorderSide(color: context.colors.line)),
        automaticallyImplyLeading: false,
        titleSpacing: context.isMobile ? 16 : 24,
        title: Row(
          children: [
            const AssistantAvatar(size: 38),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(AppStrings.chatTitle, style: text.titleMedium),
                  Text(
                    _waiting ? 'Typing…' : 'Ask me about hotels',
                    style: text.bodySmall?.copyWith(
                      color: context.colors.textMuted,
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
        actions: [
          if (!empty)
            IconButton(
              tooltip: 'New chat',
              onPressed: _waiting ? null : _startNewChat,
              icon: const Icon(Icons.add_comment_outlined),
            ),
          Builder(
            builder: (context) => IconButton(
              tooltip: 'Open menu',
              onPressed: () => Scaffold.of(context).openEndDrawer(),
              iconSize: 28,
              icon: const Icon(Icons.menu_rounded),
            ),
          ),
          const SizedBox(width: 8),
        ],
      ),
      bottomNavigationBar: AppBottomNav(
        current: AppTab.aiChat,
        onHome: widget.onHome,
        onSearch: widget.onSearch,
        // Already here.
        onAiChat: () {},
      ),
      endDrawer: AppMenuDrawer(
        onHome: widget.onHome,
        onOpenPage: widget.onOpenPage,
      ),
      body: SafeArea(
        top: false,
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 760),
            child: Column(
              children: [
                Expanded(
                  child: empty
                      ? ChatEmptyState(
                          prompts: widget.suggestedPrompts,
                          onPrompt: _send,
                        )
                      : ListView(
                          reverse: true,
                          padding: EdgeInsets.symmetric(
                            horizontal: context.isMobile ? 16 : 24,
                            vertical: 20,
                          ),
                          children: [
                            for (final item in items)
                              Padding(
                                padding: const EdgeInsets.only(top: 14),
                                child: item,
                              ),
                          ],
                        ),
                ),
                ChatInputBar(
                  enabled: !_waiting,
                  onSend: _send,
                  footnote: widget.footnote,
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _ErrorRow extends StatelessWidget {
  const _ErrorRow({required this.onRetry});

  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Icon(Icons.error_outline_rounded, color: context.colors.error),
        const SizedBox(width: 10),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                AppStrings.chatFailed,
                style: text.bodyMedium?.copyWith(color: context.colors.error),
              ),
              TextButton(
                onPressed: onRetry,
                style: TextButton.styleFrom(padding: EdgeInsets.zero),
                child: const Text('Try again'),
              ),
            ],
          ),
        ),
      ],
    );
  }
}
