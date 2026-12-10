import 'dart:async';

import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/utils/responsive.dart';
import 'guests_sheet.dart';

/// Destination box, dates and guests, at the top of the search page.
class SearchHeader extends StatefulWidget {
  const SearchHeader({
    super.key,
    required this.destination,
    required this.checkIn,
    required this.checkOut,
    required this.rooms,
    required this.guests,
    required this.onDestinationChanged,
    required this.onDatesChanged,
    required this.onGuestsChanged,
  });

  final String destination;
  final DateTime checkIn;
  final DateTime checkOut;
  final int rooms;
  final int guests;

  /// Called a moment after the user stops typing, or straight away on Enter.
  final ValueChanged<String> onDestinationChanged;
  final ValueChanged<DateTimeRange> onDatesChanged;
  final void Function(int rooms, int guests) onGuestsChanged;

  @override
  State<SearchHeader> createState() => _SearchHeaderState();
}

class _SearchHeaderState extends State<SearchHeader> {
  late final _controller = TextEditingController(text: widget.destination);
  Timer? _debounce;

  @override
  void didUpdateWidget(SearchHeader oldWidget) {
    super.didUpdateWidget(oldWidget);
    // The page can clear the destination, for example from "Show all".
    if (widget.destination != _controller.text.trim() &&
        widget.destination != oldWidget.destination) {
      _controller.text = widget.destination;
    }
  }

  @override
  void dispose() {
    _debounce?.cancel();
    _controller.dispose();
    super.dispose();
  }

  void _typed(String value) {
    setState(() {}); // Shows or hides the clear button.
    _debounce?.cancel();
    _debounce = Timer(
      const Duration(milliseconds: 450),
      () => widget.onDestinationChanged(value.trim()),
    );
  }

  void _submit(String value) {
    _debounce?.cancel();
    widget.onDestinationChanged(value.trim());
  }

  void _clear() {
    _controller.clear();
    _submit('');
  }

  Future<void> _pickDates() async {
    final today = DateUtils.dateOnly(DateTime.now());
    final picked = await showDateRangePicker(
      context: context,
      helpText: 'Check-in and check-out',
      initialDateRange: DateTimeRange(
        start: widget.checkIn,
        end: widget.checkOut,
      ),
      firstDate: today,
      lastDate: DateUtils.addDaysToDate(today, 395),
    );
    // A stay needs at least one night.
    if (picked != null && picked.duration.inDays > 0) {
      widget.onDatesChanged(picked);
    }
  }

  Future<void> _pickGuests() async {
    final picked = await showModalBottomSheet<(int, int)>(
      context: context,
      showDragHandle: true,
      backgroundColor: context.colors.surface,
      builder: (_) => GuestsSheet(rooms: widget.rooms, guests: widget.guests),
    );
    if (picked != null) widget.onGuestsChanged(picked.$1, picked.$2);
  }

  @override
  Widget build(BuildContext context) {
    final nights = widget.checkOut.difference(widget.checkIn).inDays;
    final field = TextField(
      controller: _controller,
      onChanged: _typed,
      onSubmitted: _submit,
      textInputAction: TextInputAction.search,
      textCapitalization: TextCapitalization.words,
      decoration: InputDecoration(
        hintText: 'City, area or hotel name',
        prefixIcon: const Icon(Icons.search_rounded),
        suffixIcon: _controller.text.isEmpty
            ? null
            : IconButton(
                tooltip: 'Clear',
                onPressed: _clear,
                icon: const Icon(Icons.close_rounded),
              ),
      ),
    );
    final dates = _SummaryButton(
      icon: Icons.calendar_today_outlined,
      label:
          '${_dates(widget.checkIn, widget.checkOut)} · '
          '${Formatters.count(nights, 'night')}',
      tooltip: 'Change dates',
      onPressed: _pickDates,
    );
    final guests = _SummaryButton(
      icon: Icons.person_outline_rounded,
      label:
          '${Formatters.count(widget.rooms, 'room')}, '
          '${Formatters.count(widget.guests, 'guest')}',
      tooltip: 'Change rooms and guests',
      onPressed: _pickGuests,
    );

    return Container(
      width: double.infinity,
      decoration: BoxDecoration(
        color: context.colors.surface,
        border: Border(bottom: BorderSide(color: context.colors.line)),
      ),
      padding: EdgeInsets.fromLTRB(context.gutter, 8, context.gutter, 12),
      child: Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 1144),
          child: context.isDesktop
              ? Row(
                  spacing: 12,
                  children: [
                    Expanded(child: field),
                    dates,
                    guests,
                  ],
                )
              : Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    field,
                    const SizedBox(height: 8),
                    Wrap(spacing: 6, runSpacing: 6, children: [dates, guests]),
                  ],
                ),
        ),
      ),
    );
  }
}

/// "10–11 Dec" in one month, "31 Dec – 2 Jan" across two.
String _dates(DateTime start, DateTime end) {
  final dayMonth = DateFormat('d MMM');
  if (start.year == end.year && start.month == end.month) {
    return '${start.day}–${dayMonth.format(end)}';
  }
  return '${dayMonth.format(start)} – ${dayMonth.format(end)}';
}

class _SummaryButton extends StatelessWidget {
  const _SummaryButton({
    required this.icon,
    required this.label,
    required this.tooltip,
    required this.onPressed,
  });

  final IconData icon;
  final String label;
  final String tooltip;
  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) {
    return Tooltip(
      message: tooltip,
      child: OutlinedButton.icon(
        onPressed: onPressed,
        icon: Icon(icon, size: 15),
        label: Text(label),
        style: OutlinedButton.styleFrom(
          foregroundColor: context.colors.ink,
          backgroundColor: context.colors.mist,
          side: BorderSide(color: context.colors.line),
          textStyle: Theme.of(context).textTheme.labelMedium
              ?.copyWith(fontSize: 12.5),
          minimumSize: const Size(0, 34),
          padding: const EdgeInsets.symmetric(horizontal: 11),
          visualDensity: VisualDensity.compact,
          tapTargetSize: MaterialTapTargetSize.shrinkWrap,
          shape: const StadiumBorder(),
        ),
      ),
    );
  }
}
