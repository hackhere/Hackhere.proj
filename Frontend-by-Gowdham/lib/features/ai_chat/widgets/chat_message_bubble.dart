import 'package:material_ui/material_ui.dart';

import '../../../core/constants/app_colors.dart';
import '../../../data/models/chat_message.dart';
import '../../../data/models/hotel_suggestion.dart';
import 'assistant_avatar.dart';
import 'hotel_suggestion_card.dart';

/// User messages on the right in blue; assistant messages on the left in
/// white, with any suggested hotels underneath.
class ChatMessageBubble extends StatelessWidget {
  const ChatMessageBubble({
    super.key,
    required this.message,
    required this.onViewHotel,
  });

  final ChatMessage message;
  final ValueChanged<HotelSuggestion> onViewHotel;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final fromUser = message.role == ChatRole.user;
    final maxWidth = (MediaQuery.sizeOf(context).width * 0.78).clamp(
      0.0,
      560.0,
    );

    final bubble = ConstrainedBox(
      constraints: BoxConstraints(maxWidth: maxWidth),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
        decoration: BoxDecoration(
          color: fromUser ? context.colors.primaryFill : context.colors.surface,
          border: fromUser ? null : Border.all(color: context.colors.line),
          borderRadius: BorderRadius.only(
            topLeft: const Radius.circular(18),
            topRight: const Radius.circular(18),
            bottomLeft: Radius.circular(fromUser ? 18 : 4),
            bottomRight: Radius.circular(fromUser ? 4 : 18),
          ),
        ),
        child: SelectableText(
          message.text,
          style: text.bodyMedium?.copyWith(
            color: fromUser ? Colors.white : context.colors.ink,
          ),
        ),
      ),
    );

    if (fromUser) {
      return Align(alignment: Alignment.centerRight, child: bubble);
    }
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const AssistantAvatar(),
        const SizedBox(width: 10),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              bubble,
              if (message.hotels.isNotEmpty) ...[
                const SizedBox(height: 10),
                SingleChildScrollView(
                  scrollDirection: Axis.horizontal,
                  clipBehavior: Clip.none,
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    spacing: 12,
                    children: [
                      for (final hotel in message.hotels)
                        HotelSuggestionCard(
                          hotel: hotel,
                          onTap: () => onViewHotel(hotel),
                        ),
                    ],
                  ),
                ),
              ],
            ],
          ),
        ),
      ],
    );
  }
}
