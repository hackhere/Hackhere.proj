import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../../data/models/saved_chat.dart';
import '../chat_history.dart';
import 'ai_style.dart';

/// Past chats: a side panel on wide screens, a drawer on phones. Guests are
/// asked to log in, since only account chats are kept.
class ChatHistoryPanel extends StatefulWidget {
  const ChatHistoryPanel({
    super.key,
    required this.history,
    required this.currentChatId,
    required this.refreshKey,
    required this.onOpen,
    required this.onNewChat,
    required this.onLogin,
    required this.onDeleted,
  });

  /// Null when the app has no backend.
  final ChatHistory? history;
  final String? currentChatId;

  /// Changes when the list may have changed (a reply was saved).
  final int refreshKey;
  final ValueChanged<String> onOpen;
  final VoidCallback onNewChat;
  final VoidCallback onLogin;
  final ValueChanged<String> onDeleted;

  @override
  State<ChatHistoryPanel> createState() => _ChatHistoryPanelState();
}

class _ChatHistoryPanelState extends State<ChatHistoryPanel> {
  Future<List<SavedChatSummary>>? _chats;

  bool get _available => widget.history?.isAvailable ?? false;

  @override
  void initState() {
    super.initState();
    _chats = _fetch();
  }

  @override
  void didUpdateWidget(ChatHistoryPanel old) {
    super.didUpdateWidget(old);
    if (old.refreshKey != widget.refreshKey || old.history != widget.history) {
      _chats = _fetch();
    }
  }

  Future<List<SavedChatSummary>>? _fetch() =>
      _available ? widget.history!.list() : null;

  void _load() => setState(() {
    _chats = _fetch();
  });

  Future<void> _delete(SavedChatSummary chat) async {
    final sure = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Delete this chat?'),
        content: Text('"${chat.title}" will be gone from all your devices.'),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Keep'),
          ),
          TextButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Delete'),
          ),
        ],
      ),
    );
    if (sure != true || !mounted) return;
    try {
      await widget.history!.delete(chat.id);
      widget.onDeleted(chat.id);
      _load();
    } catch (_) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text("Couldn't delete the chat. Try again.")),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Padding(
      padding: const EdgeInsets.fromLTRB(14, 16, 14, 12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              const Icon(Icons.history_rounded, color: AiStyle.cyan, size: 20),
              const SizedBox(width: 8),
              Text(
                'Past chats',
                style: text.titleMedium?.copyWith(color: AiStyle.text),
              ),
            ],
          ),
          const SizedBox(height: 14),
          _NewChatButton(onPressed: widget.onNewChat),
          const SizedBox(height: 14),
          Expanded(child: _body(context)),
        ],
      ),
    );
  }

  Widget _body(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final muted = text.bodySmall?.copyWith(color: AiStyle.muted);
    if (!_available) {
      return _Notice(
        icon: Icons.lock_outline_rounded,
        title: 'Keep your chats',
        body: widget.history == null
            ? 'Chats are saved once the app is connected to its server.'
            : 'Log in and your chats are saved to your account, so they are '
                  'here again next time, on any device.',
        action: widget.history == null
            ? null
            : FilledButton(
                onPressed: widget.onLogin,
                child: const Text('Log in'),
              ),
      );
    }
    return FutureBuilder(
      future: _chats,
      builder: (context, snapshot) {
        if (snapshot.connectionState != ConnectionState.done) {
          return const Center(
            child: SizedBox.square(
              dimension: 22,
              child: CircularProgressIndicator(
                strokeWidth: 2,
                color: AiStyle.cyan,
              ),
            ),
          );
        }
        if (snapshot.hasError) {
          return _Notice(
            icon: Icons.cloud_off_rounded,
            title: "Couldn't load your chats",
            action: TextButton(
              onPressed: _load,
              child: const Text('Try again'),
            ),
          );
        }
        final chats = snapshot.data ?? const [];
        if (chats.isEmpty) {
          return const _Notice(
            icon: Icons.chat_bubble_outline_rounded,
            title: 'No saved chats yet',
            body: 'Ask something and the chat is saved here.',
          );
        }
        return ListView.separated(
          itemCount: chats.length,
          separatorBuilder: (_, _) => const SizedBox(height: 6),
          itemBuilder: (context, i) {
            final chat = chats[i];
            final current = chat.id == widget.currentChatId;
            return Material(
              color: current ? AiStyle.glassHigh : Colors.transparent,
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(14),
                side: BorderSide(
                  color: current
                      ? AiStyle.cyan.withValues(alpha: 0.5)
                      : Colors.transparent,
                ),
              ),
              clipBehavior: Clip.antiAlias,
              child: InkWell(
                onTap: () => widget.onOpen(chat.id),
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(12, 10, 4, 10),
                  child: Row(
                    children: [
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              chat.title,
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: text.bodyMedium?.copyWith(
                                color: AiStyle.text,
                              ),
                            ),
                            const SizedBox(height: 2),
                            Text(
                              '${whenSaved(chat.updatedAt, DateTime.now())} · '
                              '${chat.messageCount} messages',
                              style: muted,
                            ),
                          ],
                        ),
                      ),
                      Tooltip(
                        message: 'Delete chat',
                        child: IconButton(
                          onPressed: () => _delete(chat),
                          iconSize: 18,
                          color: AiStyle.muted,
                          icon: const Icon(Icons.delete_outline_rounded),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            );
          },
        );
      },
    );
  }
}

/// "Just now", "5 min ago", "3 h ago", "Yesterday", then the date.
String whenSaved(DateTime saved, DateTime now) {
  final ago = now.difference(saved);
  if (ago.inMinutes < 1) return 'Just now';
  if (ago.inHours < 1) return '${ago.inMinutes} min ago';
  final today = DateUtils.dateOnly(now);
  final day = DateUtils.dateOnly(saved);
  if (day == today) return '${ago.inHours} h ago';
  if (today.difference(day).inDays == 1) return 'Yesterday';
  return DateFormat(saved.year == now.year ? 'd MMM' : 'd MMM y').format(saved);
}

class _NewChatButton extends StatelessWidget {
  const _NewChatButton({required this.onPressed});

  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) => DecoratedBox(
    decoration: BoxDecoration(
      gradient: AiStyle.neon,
      borderRadius: BorderRadius.circular(14),
      boxShadow: AiStyle.glow(AiStyle.violet, blur: 14),
    ),
    child: Material(
      type: MaterialType.transparency,
      child: InkWell(
        borderRadius: BorderRadius.circular(14),
        onTap: onPressed,
        child: const Padding(
          padding: EdgeInsets.symmetric(vertical: 12),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Icon(Icons.add_rounded, color: Colors.white, size: 20),
              SizedBox(width: 6),
              Flexible(
                child: Text(
                  'Start a new chat',
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    color: Colors.white,
                    fontWeight: FontWeight.w600,
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    ),
  );
}

class _Notice extends StatelessWidget {
  const _Notice({
    required this.icon,
    required this.title,
    this.body,
    this.action,
  });

  final IconData icon;
  final String title;
  final String? body;
  final Widget? action;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return SingleChildScrollView(
      padding: const EdgeInsets.only(top: 24),
      child: Column(
        children: [
          Icon(icon, color: AiStyle.muted, size: 30),
          const SizedBox(height: 10),
          Text(
            title,
            style: text.titleSmall?.copyWith(color: AiStyle.text),
            textAlign: TextAlign.center,
          ),
          if (body != null) ...[
            const SizedBox(height: 6),
            Text(
              body!,
              style: text.bodySmall?.copyWith(color: AiStyle.muted),
              textAlign: TextAlign.center,
            ),
          ],
          if (action != null) ...[const SizedBox(height: 14), action!],
        ],
      ),
    );
  }
}
