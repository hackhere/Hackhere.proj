import 'package:material_ui/material_ui.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/utils/amenity_icons.dart';
import '../../../data/models/hotel_details.dart';
import '../room_filters.dart';

/// Buttons for what rooms include (Breakfast included, Free Wi-Fi…) and
/// Free cancellation, then the Filters button. Tapping one shows only rooms
/// that have it. Only inclusions some room has are offered.
class InclusionBar extends StatelessWidget {
  const InclusionBar({
    super.key,
    required this.offered,
    required this.anyRefundable,
    required this.filters,
    required this.onChanged,
    required this.onOpenFilters,
  });

  final List<RoomInclusion> offered;

  /// Whether to offer the Free cancellation button.
  final bool anyRefundable;
  final RoomFilters filters;
  final ValueChanged<RoomFilters> onChanged;
  final VoidCallback onOpenFilters;

  @override
  Widget build(BuildContext context) {
    final count = filters.sheetCount;
    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      clipBehavior: Clip.none,
      child: Row(
        spacing: 8,
        children: [
          for (final inclusion in offered)
            _Toggle(
              icon: inclusion.icon,
              label: inclusion.label,
              selected: filters.inclusions.contains(inclusion),
              onChanged: (on) => onChanged(
                filters.copyWith(
                  inclusions: on
                      ? {...filters.inclusions, inclusion}
                      : ({...filters.inclusions}..remove(inclusion)),
                ),
              ),
            ),
          if (anyRefundable)
            _Toggle(
              icon: Icons.event_available_outlined,
              label: 'Free cancellation',
              selected: filters.freeCancellation,
              onChanged: (on) =>
                  onChanged(filters.copyWith(freeCancellation: on)),
            ),
          Container(width: 1, height: 28, color: context.colors.line),
          OutlinedButton.icon(
            onPressed: onOpenFilters,
            icon: const Icon(Icons.tune_rounded, size: 18),
            label: Text(count > 0 ? 'Filters ($count)' : 'Filters'),
            style: OutlinedButton.styleFrom(
              foregroundColor: count > 0
                  ? context.colors.primary
                  : context.colors.ink,
              backgroundColor: count > 0
                  ? context.colors.tint
                  : context.colors.surface,
              side: BorderSide(
                color: count > 0 ? context.colors.primary : context.colors.line,
              ),
              minimumSize: const Size(0, 40),
              shape: const StadiumBorder(),
            ),
          ),
        ],
      ),
    );
  }
}

class _Toggle extends StatelessWidget {
  const _Toggle({
    required this.icon,
    required this.label,
    required this.selected,
    required this.onChanged,
  });

  final IconData icon;
  final String label;
  final bool selected;
  final ValueChanged<bool> onChanged;

  @override
  Widget build(BuildContext context) {
    return FilterChip(
      avatar: selected
          ? null
          : Icon(icon, size: 18, color: context.colors.primary),
      label: Text(label),
      selected: selected,
      onSelected: onChanged,
      showCheckmark: true,
      selectedColor: context.colors.tint,
      checkmarkColor: context.colors.primary,
      backgroundColor: context.colors.surface,
      side: BorderSide(
        color: selected ? context.colors.primary : context.colors.line,
      ),
      shape: const StadiumBorder(),
    );
  }
}
