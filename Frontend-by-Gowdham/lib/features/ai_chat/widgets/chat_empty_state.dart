import 'package:material_ui/material_ui.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/constants/app_strings.dart';
import 'assistant_avatar.dart';

/// Greeting and suggested questions, shown before the first message.
class ChatEmptyState extends StatelessWidget {
  const ChatEmptyState({
    super.key,
    required this.prompts,
    required this.onPrompt,
  });

  final List<String> prompts;
  final ValueChanged<String> onPrompt;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Center(
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(24),
        child: Column(
          children: [
            const AssistantAvatar(size: 64),
            const SizedBox(height: 20),
            Text(
              AppStrings.chatGreeting,
              style: text.headlineSmall,
              textAlign: TextAlign.center,
            ),
            const SizedBox(height: 10),
            ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 440),
              child: Text(
                AppStrings.chatIntro,
                style: text.bodyMedium?.copyWith(
                  color: context.colors.textMuted,
                ),
                textAlign: TextAlign.center,
              ),
            ),
            if (prompts.isNotEmpty) ...[
              const SizedBox(height: 28),
              Wrap(
                alignment: WrapAlignment.center,
                spacing: 10,
                runSpacing: 10,
                children: [
                  for (final prompt in prompts)
                    ActionChip(
                      label: Text(prompt),
                      labelStyle: text.labelMedium?.copyWith(
                        color: context.colors.primary,
                      ),
                      backgroundColor: context.colors.surface,
                      side: BorderSide(color: context.colors.line),
                      shape: const StadiumBorder(),
                      onPressed: () => onPrompt(prompt),
                    ),
                ],
              ),
            ],
          ],
        ),
      ),
    );
  }
}
