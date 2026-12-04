import 'package:material_ui/material_ui.dart';

import '../../core/constants/app_colors.dart';
import '../../core/widgets/custom_button.dart';

/// Stand-in for screens that have not been built yet.
class ComingSoonScreen extends StatelessWidget {
  const ComingSoonScreen({super.key, required this.title, this.details});

  final String title;

  /// What the user selected on the homepage, echoed back to them.
  final String? details;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Scaffold(
      appBar: AppBar(backgroundColor: context.colors.surface),
      body: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: Column(
            children: [
              Icon(
                Icons.king_bed_outlined,
                size: 48,
                color: context.colors.primary,
              ),
              const SizedBox(height: 20),
              Text(
                title,
                style: text.headlineMedium,
                textAlign: TextAlign.center,
              ),
              if (details != null) ...[
                const SizedBox(height: 12),
                Text(
                  details!,
                  style: text.titleMedium,
                  textAlign: TextAlign.center,
                ),
              ],
              const SizedBox(height: 12),
              Text(
                'This page is coming soon.',
                style: text.bodyMedium?.copyWith(
                  color: context.colors.textMuted,
                ),
              ),
              const SizedBox(height: 28),
              CustomButton(
                label: 'Go back',
                onPressed: () => Navigator.of(context).maybePop(),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
