import 'package:material_ui/material_ui.dart';

import '../../../app/theme.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/utils/responsive.dart';
import '../../../core/widgets/status_message.dart';

/// Grey outlines of result cards while a list loads.
class LoadingResults extends StatelessWidget {
  const LoadingResults({
    super.key,
    this.count = 3,
    this.label = 'Loading results',
  });

  final int count;
  final String label;

  @override
  Widget build(BuildContext context) {
    Widget bar(double width, double height) => Container(
      width: width,
      height: height,
      decoration: BoxDecoration(
        color: context.colors.line.withAlpha(120),
        borderRadius: BorderRadius.circular(6),
      ),
    );
    final lines = Padding(
      padding: const EdgeInsets.all(18),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        spacing: 10,
        children: [bar(200, 20), bar(140, 14), bar(180, 14), bar(240, 14)],
      ),
    );
    return Semantics(
      label: label,
      child: Column(
        spacing: 16,
        children: [
          for (var i = 0; i < count; i++)
            Container(
              clipBehavior: Clip.antiAlias,
              decoration: BoxDecoration(
                color: context.colors.surface,
                borderRadius: BorderRadius.circular(AppTheme.radiusLarge),
              ),
              child: context.isMobile
                  ? Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        Container(height: 190, color: context.colors.tint),
                        lines,
                      ],
                    )
                  : Row(
                      children: [
                        Container(
                          width: 260,
                          height: 180,
                          color: context.colors.tint,
                        ),
                        Expanded(child: lines),
                      ],
                    ),
            ),
        ],
      ),
    );
  }
}

/// The no-results and error messages of the search page.
abstract final class SearchMessage {
  static Widget noMatches({
    required String actionLabel,
    required VoidCallback onAction,
  }) => StatusMessage(
    icon: Icons.travel_explore_rounded,
    title: 'No stays match your search',
    body: 'Try another place, or loosen your filters.',
    actionLabel: actionLabel,
    onAction: onAction,
  );

  static Widget error({required VoidCallback onRetry}) => StatusMessage(
    icon: Icons.wifi_off_rounded,
    title: "We couldn't load hotels",
    body: 'Check your connection and try again.',
    actionLabel: 'Try again',
    onAction: onRetry,
  );
}
