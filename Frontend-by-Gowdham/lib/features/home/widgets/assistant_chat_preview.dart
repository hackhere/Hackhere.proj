import 'package:material_ui/material_ui.dart';

import '../../../app/theme.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/widgets/app_image.dart';
import '../../../data/mock_data/assistant_data.dart';
import '../../../data/models/assistant_reply.dart';
import '../../../data/models/hotel.dart';

/// Chat window that shows the latest question and its sample answer.
class AssistantChatPreview extends StatelessWidget {
  const AssistantChatPreview({
    super.key,
    required this.controller,
    required this.question,
    required this.reply,
    required this.onSubmit,
    required this.onViewHotel,
  });

  final TextEditingController controller;
  final String question;
  final AssistantReply reply;
  final ValueChanged<String> onSubmit;
  final ValueChanged<Hotel> onViewHotel;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;

    return Container(
      decoration: BoxDecoration(
        color: AppColors.surface,
        borderRadius: BorderRadius.circular(AppTheme.radiusLarge),
        boxShadow: AppTheme.raisedShadow,
      ),
      clipBehavior: Clip.antiAlias,
      child: Column(
        children: [
          Container(
            color: AppColors.primary,
            padding: const EdgeInsets.all(18),
            child: Row(
              children: [
                const _AssistantAvatar(),
                const SizedBox(width: 14),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Travel Assistant',
                        style: text.titleMedium?.copyWith(color: Colors.white),
                      ),
                      Text(
                        'Preview with sample answers',
                        style: text.bodySmall?.copyWith(color: AppColors.tint),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
          // Tall enough for the longest sample answer, so the page stays still.
          ConstrainedBox(
            constraints: const BoxConstraints(minHeight: 380),
            child: Padding(
              padding: const EdgeInsets.all(18),
              child: AnimatedSwitcher(
                duration: const Duration(milliseconds: 300),
                layoutBuilder: (current, previous) => Stack(
                  alignment: Alignment.topCenter,
                  children: [...previous, ?current],
                ),
                child: Column(
                  key: ValueKey(question),
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const _Bubble(AssistantData.greeting),
                    _Bubble(question, fromUser: true),
                    _Bubble(reply.message),
                    for (final hotel in reply.hotels)
                      _HotelResult(
                        hotel: hotel,
                        onTap: () => onViewHotel(hotel),
                      ),
                  ],
                ),
              ),
            ),
          ),
          const Divider(height: 1, color: AppColors.line),
          Padding(
            padding: const EdgeInsets.fromLTRB(18, 10, 10, 10),
            child: Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: controller,
                    onSubmitted: onSubmit,
                    textInputAction: TextInputAction.send,
                    style: text.bodyMedium,
                    decoration: InputDecoration(
                      border: InputBorder.none,
                      hintText: 'Ask about hotels',
                      hintStyle: text.bodyMedium?.copyWith(
                        color: AppColors.textMuted,
                      ),
                    ),
                  ),
                ),
                IconButton.filled(
                  tooltip: 'Send message',
                  onPressed: () => onSubmit(controller.text),
                  icon: const Icon(Icons.arrow_upward_rounded),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _Bubble extends StatelessWidget {
  const _Bubble(this.message, {this.fromUser = false});

  final String message;
  final bool fromUser;

  @override
  Widget build(BuildContext context) {
    const round = Radius.circular(16);
    const tight = Radius.circular(4);
    return Align(
      alignment: fromUser ? Alignment.centerRight : Alignment.centerLeft,
      child: Container(
        constraints: const BoxConstraints(maxWidth: 380),
        margin: const EdgeInsets.only(bottom: 12),
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 11),
        decoration: BoxDecoration(
          color: fromUser ? AppColors.primary : AppColors.mist,
          borderRadius: BorderRadius.only(
            topLeft: round,
            topRight: round,
            bottomLeft: fromUser ? round : tight,
            bottomRight: fromUser ? tight : round,
          ),
        ),
        child: Text(
          message,
          style: Theme.of(context).textTheme.bodyMedium
              ?.copyWith(color: fromUser ? Colors.white : AppColors.ink),
        ),
      ),
    );
  }
}

class _HotelResult extends StatelessWidget {
  const _HotelResult({required this.hotel, required this.onTap});

  final Hotel hotel;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: Material(
        color: AppColors.surface,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(AppTheme.radiusSmall),
          side: const BorderSide(color: AppColors.line),
        ),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: onTap,
          child: Row(
            children: [
              SizedBox(width: 84, height: 72, child: AppImage(hotel.image)),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(hotel.name, style: text.titleSmall),
                    Text(
                      '${hotel.city} · ${Formatters.inr(hotel.pricePerNight)} per night',
                      style: text.bodySmall?.copyWith(
                        color: AppColors.textMuted,
                      ),
                    ),
                  ],
                ),
              ),
              const Icon(Icons.chevron_right_rounded, color: AppColors.primary),
              const SizedBox(width: 8),
            ],
          ),
        ),
      ),
    );
  }
}

/// The assistant's face: a concierge bell.
class _AssistantAvatar extends StatelessWidget {
  const _AssistantAvatar();

  static const double size = 52;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        color: AppColors.accentLight,
        borderRadius: BorderRadius.circular(AppTheme.radiusSmall),
      ),
      child: Icon(
        Icons.room_service_rounded,
        size: size * 0.58,
        color: AppColors.primary,
      ),
    );
  }
}
