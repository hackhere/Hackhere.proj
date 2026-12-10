import 'dart:ui' show ImageFilter;

import 'package:material_ui/material_ui.dart';

import '../../../app/theme.dart';
import '../../../core/constants/app_strings.dart';
import '../../../core/utils/responsive.dart';
import '../../../core/widgets/app_bottom_nav.dart';
import '../../../core/widgets/app_menu_drawer.dart';
import '../../../data/models/chat_message.dart';
import '../../../data/models/hotel_suggestion.dart';
import '../chat_history.dart';
import '../widgets/ai_backdrop.dart';
import '../widgets/ai_style.dart';
import '../widgets/assistant_avatar.dart';
import '../widgets/chat_empty_state.dart';
import '../widgets/chat_history_panel.dart';
import '../widgets/chat_input_bar.dart';
import '../widgets/chat_message_bubble.dart';
import '../widgets/typing_indicator.dart';

/// AI chat page. It shows the conversation; whoever shows it supplies the
/// answers through [onAsk], or through [history] when the user is signed in,
/// which also keeps their past chats.
class AiChatScreen extends StatefulWidget {
  const AiChatScreen({
    super.key,
    required this.onAsk,
    required this.onViewHotel,
    this.history,
    this.onLogin,
    this.suggestedPrompts = const [],
    this.footnote,
    required this.onHome,
    required this.onSearch,
    required this.onOpenPage,
  });

  /// Gets the assistant's answer when chats aren't saved (guests). Receives
  /// the whole conversation, ending with the user's latest message. Throw to
  /// show the user an error.
  final Future<ChatMessage> Function(List<ChatMessage> conversation) onAsk;
  final ValueChanged<HotelSuggestion> onViewHotel;

  /// Saved chats. When it's available (signed in), answers come from it and
  /// each chat is kept on the account.
  final ChatHistory? history;

  /// Opens the login page, from the past chats panel.
  final VoidCallback? onLogin;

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
  final _scaffold = GlobalKey<ScaffoldState>();
  final _messages = <ChatMessage>[];
  bool _waiting = false;
  bool _failed = false;
  bool _opening = false;

  /// The saved chat on screen; null for a new or unsaved one.
  String? _chatId;

  /// Bumped when the saved chats may have changed, to reload the list.
  int _historyVersion = 0;

  bool get _saving => widget.history?.isAvailable ?? false;

  @override
  void initState() {
    super.initState();
    widget.history?.changes.addListener(_accountChanged);
  }

  @override
  void didUpdateWidget(AiChatScreen old) {
    super.didUpdateWidget(old);
    if (old.history != widget.history) {
      old.history?.changes.removeListener(_accountChanged);
      widget.history?.changes.addListener(_accountChanged);
    }
  }

  @override
  void dispose() {
    widget.history?.changes.removeListener(_accountChanged);
    super.dispose();
  }

  /// Logged in or out: a saved chat shouldn't stay on screen after logging
  /// out, and the list is someone else's now.
  void _accountChanged() {
    if (!mounted) return;
    setState(() {
      if (!_saving && _chatId != null) {
        _messages.clear();
        _chatId = null;
        _failed = false;
      }
      _historyVersion++;
    });
  }

  Future<void> _send(String text) async {
    final message = text.trim();
    if (message.isEmpty || _waiting || _opening) return;
    setState(() => _messages.add(ChatMessage.user(message)));
    await _fetchReply();
  }

  Future<void> _fetchReply() async {
    setState(() {
      _waiting = true;
      _failed = false;
    });
    try {
      final conversation = List<ChatMessage>.unmodifiable(_messages);
      final history = widget.history;
      if (history != null && history.isAvailable) {
        final turn = await history.ask(conversation, chatId: _chatId);
        if (!mounted) return;
        setState(() {
          _messages.add(turn.reply);
          _chatId = turn.chatId;
          _historyVersion++;
        });
      } else {
        final reply = await widget.onAsk(conversation);
        if (mounted) setState(() => _messages.add(reply));
      }
    } catch (_) {
      if (mounted) setState(() => _failed = true);
    } finally {
      if (mounted) setState(() => _waiting = false);
    }
  }

  void _startNewChat() {
    _closeDrawer();
    setState(() {
      _messages.clear();
      _chatId = null;
      _failed = false;
    });
  }

  Future<void> _openSaved(String id) async {
    _closeDrawer();
    if (_waiting || id == _chatId) return;
    setState(() => _opening = true);
    try {
      final thread = await widget.history!.open(id);
      if (!mounted) return;
      setState(() {
        _messages
          ..clear()
          ..addAll(thread.messages);
        _chatId = thread.id;
        _failed = false;
      });
    } catch (_) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text("Couldn't open that chat. Try again.")),
      );
      setState(() => _historyVersion++);
    } finally {
      if (mounted) setState(() => _opening = false);
    }
  }

  /// A deleted chat that's open is cleared; the list stays open.
  void _deleted(String id) {
    if (id != _chatId) return;
    setState(() {
      _messages.clear();
      _chatId = null;
      _failed = false;
    });
  }

  void _closeDrawer() {
    if (_scaffold.currentState?.isDrawerOpen ?? false) {
      _scaffold.currentState!.closeDrawer();
    }
  }

  Widget _historyPanel() => ChatHistoryPanel(
    history: widget.history,
    currentChatId: _chatId,
    refreshKey: _historyVersion,
    onOpen: _openSaved,
    onNewChat: _startNewChat,
    onLogin: () {
      _closeDrawer();
      widget.onLogin?.call();
    },
    onDeleted: _deleted,
  );

  @override
  Widget build(BuildContext context) {
    final wide = MediaQuery.sizeOf(context).width >= 1100;
    final empty = _messages.isEmpty && !_waiting;
    final top = MediaQuery.paddingOf(context).top + kToolbarHeight;

    // Newest first: the list is reversed so it stays pinned to the bottom.
    final items = <Widget>[
      if (_waiting) const TypingIndicator(),
      if (_failed) _ErrorRow(onRetry: _fetchReply),
      for (final message in _messages.reversed)
        ChatMessageBubble(message: message, onViewHotel: widget.onViewHotel),
    ];

    final chat = Column(
      children: [
        Expanded(
          child: _opening
              ? const Center(
                  child: CircularProgressIndicator(color: AiStyle.cyan),
                )
              : empty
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
          enabled: !_waiting && !_opening,
          onSend: _send,
          footnote: widget.footnote,
        ),
      ],
    );

    return Theme(
      data: AppTheme.dark,
      child: Scaffold(
        key: _scaffold,
        backgroundColor: AiStyle.space,
        extendBodyBehindAppBar: true,
        appBar: _GlassAppBar(
          waiting: _waiting,
          saving: _saving,
          actions: [
            if (!wide)
              _BarButton(
                tooltip: 'Past chats',
                icon: Icons.history_rounded,
                onPressed: () => _scaffold.currentState?.openDrawer(),
              ),
            if (!empty)
              _BarButton(
                tooltip: 'New chat',
                icon: Icons.add_comment_outlined,
                onPressed: _waiting ? null : _startNewChat,
              ),
            Builder(
              builder: (context) => _BarButton(
                tooltip: 'Open menu',
                icon: Icons.menu_rounded,
                onPressed: () => Scaffold.of(context).openEndDrawer(),
              ),
            ),
            const SizedBox(width: 8),
          ],
        ),
        drawer: wide
            ? null
            : Drawer(
                backgroundColor: AiStyle.space.withValues(alpha: 0.94),
                child: SafeArea(child: _historyPanel()),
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
        body: AiBackdrop(
          seed: _messages.length,
          child: Padding(
            padding: EdgeInsets.only(top: top),
            child: SafeArea(
              top: false,
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  if (wide)
                    Padding(
                      padding: const EdgeInsets.fromLTRB(16, 12, 0, 16),
                      child: SizedBox(
                        width: 290,
                        child: GlassPanel(child: _historyPanel()),
                      ),
                    ),
                  Expanded(
                    child: Center(
                      child: ConstrainedBox(
                        constraints: const BoxConstraints(maxWidth: 780),
                        child: chat,
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// A see-through bar that blurs the conversation scrolling under it.
class _GlassAppBar extends StatelessWidget implements PreferredSizeWidget {
  const _GlassAppBar({
    required this.waiting,
    required this.saving,
    required this.actions,
  });

  final bool waiting;
  final bool saving;
  final List<Widget> actions;

  @override
  Size get preferredSize => const Size.fromHeight(kToolbarHeight);

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return ClipRect(
      child: BackdropFilter(
        filter: ImageFilter.blur(sigmaX: 16, sigmaY: 16),
        child: AppBar(
          backgroundColor: AiStyle.space.withValues(alpha: 0.55),
          surfaceTintColor: Colors.transparent,
          shape: const Border(bottom: BorderSide(color: AiStyle.edge)),
          automaticallyImplyLeading: false,
          titleSpacing: context.isMobile ? 16 : 24,
          title: Row(
            children: [
              AssistantAvatar(size: 38, active: waiting),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      AppStrings.chatTitle,
                      style: text.titleMedium?.copyWith(color: AiStyle.text),
                    ),
                    Row(
                      children: [
                        Container(
                          width: 7,
                          height: 7,
                          decoration: BoxDecoration(
                            shape: BoxShape.circle,
                            color: waiting ? AiStyle.magenta : AiStyle.cyan,
                            boxShadow: AiStyle.glow(AiStyle.cyan, blur: 8),
                          ),
                        ),
                        const SizedBox(width: 6),
                        Flexible(
                          child: Text(
                            waiting
                                ? 'Typing…'
                                : saving
                                ? 'Online · chats saved'
                                : 'Online · trip planner',
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: text.bodySmall?.copyWith(
                              color: AiStyle.muted,
                            ),
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
            ],
          ),
          actions: actions,
        ),
      ),
    );
  }
}

class _BarButton extends StatelessWidget {
  const _BarButton({
    required this.tooltip,
    required this.icon,
    required this.onPressed,
  });

  final String tooltip;
  final IconData icon;
  final VoidCallback? onPressed;

  @override
  Widget build(BuildContext context) => Tooltip(
    message: tooltip,
    child: IconButton(
      onPressed: onPressed,
      color: AiStyle.text,
      icon: Icon(icon, semanticLabel: tooltip),
    ),
  );
}

class _ErrorRow extends StatelessWidget {
  const _ErrorRow({required this.onRetry});

  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return GlassPanel(
      color: AiStyle.danger.withValues(alpha: 0.08),
      border: Border.all(color: AiStyle.danger.withValues(alpha: 0.4)),
      padding: const EdgeInsets.fromLTRB(14, 12, 14, 4),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Icon(Icons.error_outline_rounded, color: AiStyle.danger),
          const SizedBox(width: 10),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  AppStrings.chatFailed,
                  style: text.bodyMedium?.copyWith(color: AiStyle.text),
                ),
                TextButton(
                  onPressed: onRetry,
                  style: TextButton.styleFrom(
                    padding: EdgeInsets.zero,
                    foregroundColor: AiStyle.cyan,
                  ),
                  child: const Text('Try again'),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
