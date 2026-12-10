import 'package:material_ui/material_ui.dart';

import '../../../data/models/chat_message.dart';
import '../../../data/models/hotel_suggestion.dart';
import 'ai_style.dart';
import 'assistant_avatar.dart';
import 'hotel_suggestion_card.dart';

/// The user's messages on the right in a neon gradient; the assistant's on the
/// left in frosted glass, with any suggested hotels underneath.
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
    final radius = BorderRadius.only(
      topLeft: const Radius.circular(20),
      topRight: const Radius.circular(20),
      bottomLeft: Radius.circular(fromUser ? 20 : 6),
      bottomRight: Radius.circular(fromUser ? 6 : 20),
    );
    final content = SelectableText(
      message.text,
      style: text.bodyMedium?.copyWith(
        color: fromUser ? Colors.white : AiStyle.text,
        height: 1.45,
      ),
    );

    if (fromUser) {
      return Align(
        alignment: Alignment.centerRight,
        child: ConstrainedBox(
          constraints: BoxConstraints(maxWidth: maxWidth),
          child: DecoratedBox(
            decoration: BoxDecoration(
              borderRadius: radius,
              gradient: const LinearGradient(
                colors: [Color(0xFF0EA5C6), AiStyle.violet],
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
              ),
              boxShadow: AiStyle.glow(AiStyle.violet, blur: 18),
            ),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
              child: content,
            ),
          ),
        ),
      );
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
              ConstrainedBox(
                constraints: BoxConstraints(maxWidth: maxWidth),
                child: GlassPanel(
                  radius: radius,
                  padding: const EdgeInsets.symmetric(
                    horizontal: 16,
                    vertical: 12,
                  ),
                  child: content,
                ),
              ),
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
