import 'package:material_ui/material_ui.dart';

import '../../../core/api/api_exception.dart';
import '../../../core/constants/app_colors.dart';
import '../../../data/models/chat_message.dart';
import '../../ai_chat/widgets/chat_input_bar.dart';
import '../../ai_chat/widgets/chat_message_bubble.dart';
import '../../ai_chat/widgets/typing_indicator.dart';
import 'details_section.dart';

/// A short conversation about this hotel only, answered from its listing.
class HotelAssistant extends StatefulWidget {
  const HotelAssistant({
    super.key,
    required this.hotelName,
    required this.onAsk,
    this.footnote,
    this.suggestions = defaultSuggestions,
    this.intro,
  });

  final String hotelName;

  /// Answers the last question in the conversation.
  final Future<ChatMessage> Function(List<ChatMessage> conversation) onAsk;
  final String? footnote;

  /// Questions offered before the first one is asked.
  final List<String> suggestions;

  /// The line above the suggestions. Defaults to one about the whole hotel.
  final String? intro;

  /// Most messages sent with a question (the backend allows 20).
  static const maxMessages = 20;

  static const defaultSuggestions = [
    'What time is check-in?',
    'Is breakfast included?',
    'Can I cancel for free?',
    'Is there parking?',
  ];

  @override
  State<HotelAssistant> createState() => _HotelAssistantState();
}

class _HotelAssistantState extends State<HotelAssistant> {
  final _messages = <ChatMessage>[];
  bool _waiting = false;
  String? _error;

  Future<void> _ask(String question) async {
    final trimmed = question.trim();
    if (trimmed.isEmpty || _waiting) return;
    setState(() {
      _messages.add(ChatMessage.user(trimmed));
      _waiting = true;
      _error = null;
    });
    await _send();
  }

  Future<void> _send() async {
    final start = _messages.length > HotelAssistant.maxMessages
        ? _messages.length - HotelAssistant.maxMessages
        : 0;
    try {
      final reply = await widget.onAsk(_messages.sublist(start));
      if (!mounted) return;
      setState(() {
        _messages.add(reply);
        _waiting = false;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _waiting = false;
        _error = error is ApiException && error.code == 'too_many_attempts'
            ? 'Too many questions for now. Try again in a minute.'
            : "We couldn't get an answer.";
      });
    }
  }

  void _retry() {
    setState(() {
      _waiting = true;
      _error = null;
    });
    _send();
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return DetailsPanel(
      padding: const EdgeInsets.fromLTRB(16, 16, 16, 4),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (_messages.isEmpty) ...[
            Text(
              widget.intro ??
                  'Ask anything about ${widget.hotelName}: rooms, prices, '
                      'check-in, amenities or house rules.',
              style: text.bodyMedium?.copyWith(color: context.colors.textMuted),
            ),
            const SizedBox(height: 12),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                for (final suggestion in widget.suggestions)
                  ActionChip(
                    label: Text(suggestion),
                    onPressed: () => _ask(suggestion),
                  ),
              ],
            ),
          ] else
            Column(
              spacing: 14,
              children: [
                for (final message in _messages)
                  ChatMessageBubble(message: message, onViewHotel: (_) {}),
                if (_waiting) const TypingIndicator(),
              ],
            ),
          if (_error != null) ...[
            const SizedBox(height: 12),
            Row(
              children: [
                Icon(Icons.error_outline_rounded, color: context.colors.error),
                const SizedBox(width: 8),
                Expanded(child: Text(_error!, style: text.bodyMedium)),
                TextButton(onPressed: _retry, child: const Text('Try again')),
              ],
            ),
          ],
          ChatInputBar(
            enabled: !_waiting && _error == null,
            onSend: _ask,
            hintText: 'Ask about this hotel',
            footnote:
                widget.footnote ??
                "Answers come from the hotel's listing. Check important "
                    'details with the hotel.',
          ),
        ],
      ),
    );
  }
}
