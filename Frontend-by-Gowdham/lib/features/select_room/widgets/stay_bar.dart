import 'package:material_ui/material_ui.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/utils/formatters.dart';
import '../../../data/models/hotel_search_query.dart';
import '../../search/widgets/guests_sheet.dart';

/// The dates, rooms and guests the prices are for, with buttons to change
/// them. Without dates, rooms show usual prices and no availability.
class StayBar extends StatelessWidget {
  const StayBar({
    super.key,
    required this.query,
    required this.destination,
    required this.onChanged,
  });

  final HotelSearchQuery? query;

  /// Kept on the new query, for going back to search.
  final String destination;
  final ValueChanged<HotelSearchQuery> onChanged;

  Future<void> _pickDates(BuildContext context) async {
    final today = DateUtils.dateOnly(DateTime.now());
    final current = query;
    final picked = await showDateRangePicker(
      context: context,
      helpText: 'Check-in and check-out',
      initialDateRange: current == null
          ? null
          : DateTimeRange(start: current.checkIn, end: current.checkOut),
      firstDate: today,
      lastDate: DateUtils.addDaysToDate(today, 395),
    );
    // A stay needs at least one night.
    if (picked == null || picked.duration.inDays < 1) return;
    onChanged(
      HotelSearchQuery(
        destination: destination,
        checkIn: picked.start,
        checkOut: picked.end,
        rooms: current?.rooms ?? 1,
        guests: current?.guests ?? 2,
      ),
    );
  }

  Future<void> _pickGuests(BuildContext context) async {
    final current = query;
    final picked = await showModalBottomSheet<(int, int)>(
      context: context,
      showDragHandle: true,
      backgroundColor: context.colors.surface,
      builder: (_) =>
          GuestsSheet(rooms: current?.rooms ?? 1, guests: current?.guests ?? 2),
    );
    if (picked == null) return;
    // Rooms and guests need dates too: tomorrow, for one night, until the
    // user picks theirs.
    final tomorrow = DateUtils.addDaysToDate(
      DateUtils.dateOnly(DateTime.now()),
      1,
    );
    onChanged(
      HotelSearchQuery(
        destination: destination,
        checkIn: current?.checkIn ?? tomorrow,
        checkOut: current?.checkOut ?? DateUtils.addDaysToDate(tomorrow, 1),
        rooms: picked.$1,
        guests: picked.$2,
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final current = query;
    return Wrap(
      spacing: 8,
      runSpacing: 8,
      crossAxisAlignment: WrapCrossAlignment.center,
      children: [
        _Button(
          icon: Icons.calendar_today_outlined,
          label: current == null
              ? 'Add dates'
              : '${Formatters.date(current.checkIn)} – '
                    '${Formatters.date(current.checkOut)} · '
                    '${Formatters.count(current.nights, 'night')}',
          highlighted: current == null,
          onPressed: () => _pickDates(context),
        ),
        _Button(
          icon: Icons.person_outline_rounded,
          label: current == null
              ? 'Rooms and guests'
              : '${Formatters.count(current.rooms, 'room')} · '
                    '${Formatters.count(current.guests, 'guest')}',
          onPressed: () => _pickGuests(context),
        ),
      ],
    );
  }
}

class _Button extends StatelessWidget {
  const _Button({
    required this.icon,
    required this.label,
    required this.onPressed,
    this.highlighted = false,
  });

  final IconData icon;
  final String label;
  final VoidCallback onPressed;
  final bool highlighted;

  @override
  Widget build(BuildContext context) {
    return OutlinedButton.icon(
      onPressed: onPressed,
      icon: Icon(icon, size: 18),
      label: Text(label),
      style: OutlinedButton.styleFrom(
        foregroundColor: highlighted
            ? context.colors.primary
            : context.colors.ink,
        backgroundColor: highlighted
            ? context.colors.tint
            : context.colors.surface,
        side: BorderSide(
          color: highlighted ? context.colors.primary : context.colors.line,
        ),
        textStyle: Theme.of(context).textTheme.labelMedium,
        minimumSize: const Size(0, 40),
        padding: const EdgeInsets.symmetric(horizontal: 14),
        shape: const StadiumBorder(),
      ),
    );
  }
}
