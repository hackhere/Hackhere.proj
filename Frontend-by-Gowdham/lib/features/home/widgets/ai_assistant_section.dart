import 'package:material_ui/material_ui.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/constants/app_strings.dart';
import '../../../core/utils/responsive.dart';
import '../../../core/widgets/custom_button.dart';
import '../../../core/widgets/section_container.dart';
import '../../../core/widgets/section_heading.dart';
import '../../../data/mock_data/assistant_data.dart';
import '../../../data/models/hotel.dart';
import 'assistant_chat_preview.dart';

class AiAssistantSection extends StatefulWidget {
  const AiAssistantSection({
    super.key,
    required this.onTalk,
    required this.onViewHotel,
  });

  final VoidCallback onTalk;
  final ValueChanged<Hotel> onViewHotel;

  @override
  State<AiAssistantSection> createState() => _AiAssistantSectionState();
}

class _AiAssistantSectionState extends State<AiAssistantSection> {
  final _input = TextEditingController();

  /// Latest question asked; starts on a sample so the preview is never empty.
  String _question = AssistantData.suggestedPrompts.first;

  @override
  void dispose() {
    _input.dispose();
    super.dispose();
  }

  void _ask(String question) {
    final trimmed = question.trim();
    if (trimmed.isEmpty) return;
    _input.clear();
    setState(() => _question = trimmed);
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final question = _question;

    final copy = Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const SectionHeading(
          title: AppStrings.assistantTitle,
          description: AppStrings.assistantDescription,
        ),
        const SizedBox(height: 28),
        Text('Try asking', style: text.titleMedium),
        const SizedBox(height: 12),
        Wrap(
          spacing: 10,
          runSpacing: 10,
          children: [
            for (final prompt in AssistantData.suggestedPrompts)
              ChoiceChip(
                label: Text(prompt),
                labelStyle: text.labelMedium?.copyWith(
                  color: prompt == question ? Colors.white : AppColors.ink,
                ),
                showCheckmark: false,
                selected: prompt == question,
                onSelected: (_) => _ask(prompt),
              ),
          ],
        ),
        const SizedBox(height: 32),
        CustomButton(
          label: AppStrings.assistantCta,
          icon: Icons.chat_bubble_outline_rounded,
          expand: context.isMobile,
          onPressed: widget.onTalk,
        ),
      ],
    );
    final chat = AssistantChatPreview(
      controller: _input,
      question: question,
      reply: AssistantData.replyTo(question),
      onSubmit: _ask,
      onViewHotel: widget.onViewHotel,
    );

    return SectionContainer(
      color: AppColors.tint,
      child: context.isDesktop
          ? Row(
              children: [
                Expanded(child: copy),
                const SizedBox(width: 72),
                Expanded(child: chat),
              ],
            )
          : Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [copy, const SizedBox(height: 36), chat],
            ),
    );
  }
}
