import 'package:material_ui/material_ui.dart';

import '../../../core/constants/app_colors.dart';
import '../../../data/models/hotel_search_query.dart';

/// Result count, the Filters button on smaller screens, and sorting.
class ResultsToolbar extends StatelessWidget {
  const ResultsToolbar({
    super.key,
    required this.count,
    required this.loading,
    required this.destination,
    required this.sort,
    required this.onSortChanged,
    required this.activeFilters,
    required this.onOpenFilters,
  });

  /// Null while loading or after an error.
  final int? count;
  final bool loading;
  final String destination;
  final HotelSort sort;
  final ValueChanged<HotelSort> onSortChanged;

  /// Number of filters set, or null to hide the Filters button.
  final int? activeFilters;
  final VoidCallback onOpenFilters;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final place = destination.isEmpty ? 'all destinations' : destination;
    final summary = switch (count) {
      null when loading => 'Searching $place…',
      null => 'Stays in $place',
      0 => 'No stays in $place',
      1 => '1 stay in $place',
      _ => '$count stays in $place',
    };

    return Wrap(
      spacing: 8,
      runSpacing: 8,
      crossAxisAlignment: WrapCrossAlignment.center,
      alignment: WrapAlignment.spaceBetween,
      children: [
        Semantics(
          liveRegion: true,
          child: Text(summary, style: text.titleMedium),
        ),
        Row(
          mainAxisSize: MainAxisSize.min,
          spacing: 8,
          children: [
            if (activeFilters != null)
              OutlinedButton.icon(
                onPressed: onOpenFilters,
                icon: const Icon(Icons.tune_rounded, size: 18),
                label: Text(
                  activeFilters! > 0 ? 'Filters ($activeFilters)' : 'Filters',
                ),
                style: _style(context, highlighted: activeFilters! > 0),
              ),
            PopupMenuButton<HotelSort>(
              tooltip: 'Sort results',
              initialValue: sort,
              onSelected: onSortChanged,
              itemBuilder: (_) => [
                for (final option in HotelSort.values)
                  PopupMenuItem(value: option, child: Text(option.label)),
              ],
              child: IgnorePointer(
                child: OutlinedButton.icon(
                  onPressed: () {},
                  icon: const Icon(Icons.swap_vert_rounded, size: 18),
                  label: Text(sort.label),
                  style: _style(context),
                ),
              ),
            ),
          ],
        ),
      ],
    );
  }

  ButtonStyle _style(
    BuildContext context, {
    bool highlighted = false,
  }) => OutlinedButton.styleFrom(
    foregroundColor: highlighted ? context.colors.primary : context.colors.ink,
    backgroundColor: highlighted ? context.colors.tint : context.colors.surface,
    side: BorderSide(
      color: highlighted ? context.colors.primary : context.colors.line,
    ),
    textStyle: Theme.of(context).textTheme.labelMedium,
    minimumSize: const Size(0, 40),
    padding: const EdgeInsets.symmetric(horizontal: 14),
    shape: const StadiumBorder(),
  );
}
