import 'package:material_ui/material_ui.dart';

import '../../../core/constants/app_strings.dart';
import 'ai_style.dart';
import 'assistant_avatar.dart';

/// Greeting, what the assistant can do, and suggested questions, shown before
/// the first message.
class ChatEmptyState extends StatelessWidget {
  const ChatEmptyState({
    super.key,
    required this.prompts,
    required this.onPrompt,
  });

  final List<String> prompts;
  final ValueChanged<String> onPrompt;

  static const _skills = [
    (
      Icons.route_rounded,
      'Plan a trip',
      'Plan a 3-day trip to Goa for two, with a stay near the beach',
    ),
    (
      Icons.travel_explore_rounded,
      'Find the right stay',
      'Find a quiet hotel in Coimbatore with a pool',
    ),
    (
      Icons.currency_rupee_rounded,
      'Price a stay',
      'What would 2 nights at a top-rated hotel in Chennai cost?',
    ),
    (
      Icons.forum_rounded,
      'Ask anything',
      'What can I do in Bangalore on a weekend?',
    ),
  ];

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Center(
      child: SingleChildScrollView(
        padding: const EdgeInsets.fromLTRB(20, 28, 20, 20),
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 620),
          child: Column(
            children: [
              const AssistantAvatar(size: 76),
              const SizedBox(height: 18),
              Text('TRAVEL AI  ·  ONLINE', style: AiStyle.label(context)),
              const SizedBox(height: 10),
              NeonText(
                AppStrings.chatGreeting,
                style: text.headlineSmall?.copyWith(
                  fontWeight: FontWeight.w700,
                ),
                textAlign: TextAlign.center,
              ),
              const SizedBox(height: 10),
              ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 460),
                child: Text(
                  AppStrings.chatIntro,
                  style: text.bodyMedium?.copyWith(color: AiStyle.muted),
                  textAlign: TextAlign.center,
                ),
              ),
              const SizedBox(height: 26),
              LayoutBuilder(
                builder: (context, constraints) {
                  final columns = constraints.maxWidth >= 520 ? 4 : 2;
                  const gap = 10.0;
                  final width =
                      ((constraints.maxWidth - gap * (columns - 1)) / columns)
                          .clamp(0.0, double.infinity);
                  return Wrap(
                    spacing: gap,
                    runSpacing: gap,
                    children: [
                      for (final (icon, title, prompt) in _skills)
                        ConstrainedBox(
                          constraints: BoxConstraints.tightFor(width: width)
                              .copyWith(minHeight: 116),
                          child: _SkillTile(
                            icon: icon,
                            title: title,
                            onTap: () => onPrompt(prompt),
                          ),
                        ),
                    ],
                  );
                },
              ),
              if (prompts.isNotEmpty) ...[
                const SizedBox(height: 24),
                Text('TRY ASKING', style: AiStyle.label(context)),
                const SizedBox(height: 12),
                Wrap(
                  alignment: WrapAlignment.center,
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    for (final prompt in prompts)
                      _PromptPill(
                        prompt: prompt,
                        onTap: () => onPrompt(prompt),
                      ),
                  ],
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

class _SkillTile extends StatelessWidget {
  const _SkillTile({
    required this.icon,
    required this.title,
    required this.onTap,
  });

  final IconData icon;
  final String title;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => GlassPanel(
    radius: BorderRadius.circular(18),
    child: Material(
      type: MaterialType.transparency,
      child: InkWell(
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Container(
                padding: const EdgeInsets.all(8),
                decoration: BoxDecoration(
                  borderRadius: BorderRadius.circular(12),
                  gradient: LinearGradient(
                    colors: [
                      AiStyle.cyan.withValues(alpha: 0.22),
                      AiStyle.violet.withValues(alpha: 0.22),
                    ],
                  ),
                ),
                child: Icon(icon, size: 20, color: AiStyle.cyan),
              ),
              const SizedBox(height: 10),
              Text(
                title,
                maxLines: 2,
                overflow: TextOverflow.ellipsis,
                style: Theme.of(context).textTheme.titleSmall
                    ?.copyWith(color: AiStyle.text),
              ),
            ],
          ),
        ),
      ),
    ),
  );
}

class _PromptPill extends StatelessWidget {
  const _PromptPill({required this.prompt, required this.onTap});

  final String prompt;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => GlassPanel(
    radius: BorderRadius.circular(40),
    child: Material(
      type: MaterialType.transparency,
      child: InkWell(
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 9),
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              Flexible(
                child: Text(
                  prompt,
                  style: Theme.of(context).textTheme.labelMedium
                      ?.copyWith(color: AiStyle.text),
                ),
              ),
              const SizedBox(width: 6),
              const Icon(
                Icons.north_east_rounded,
                size: 14,
                color: AiStyle.cyan,
              ),
            ],
          ),
        ),
      ),
    ),
  );
}
