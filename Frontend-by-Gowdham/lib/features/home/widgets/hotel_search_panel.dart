import 'package:material_ui/material_ui.dart';

import '../../../app/theme.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/utils/responsive.dart';
import '../../../core/widgets/custom_button.dart';
import '../../../data/models/hotel_search_criteria.dart';
import 'search_field.dart';

class HotelSearchPanel extends StatefulWidget {
  const HotelSearchPanel({
    super.key,
    required this.onSearch,
    this.destinations = const [],
  });

  final ValueChanged<HotelSearchCriteria> onSearch;

  /// Suggested as the user types. Any destination can still be typed.
  final List<String> destinations;

  @override
  State<HotelSearchPanel> createState() => _HotelSearchPanelState();
}

class _HotelSearchPanelState extends State<HotelSearchPanel> {
  static const _maxRooms = 6;
  static const _maxGuests = 12;

  final _destination = TextEditingController();
  final _destinationFocus = FocusNode();
  final _preferredLocationFocus = FocusNode();
  final _preferredLocation = TextEditingController();
  late DateTime _checkIn;
  late DateTime _checkOut;
  int _rooms = 1;
  int _guests = 2;
  bool _destinationMissing = false;

  DateTime get _today => DateUtils.dateOnly(DateTime.now());

  @override
  void initState() {
    super.initState();
    _checkIn = DateUtils.addDaysToDate(_today, 1);
    _checkOut = DateUtils.addDaysToDate(_today, 2);
    _destination.addListener(() {
      if (_destinationMissing && _destination.text.trim().isNotEmpty) {
        setState(() => _destinationMissing = false);
      }
    });
  }

  @override
  void dispose() {
    _destination.dispose();
    _destinationFocus.dispose();
    _preferredLocationFocus.dispose();
    _preferredLocation.dispose();
    super.dispose();
  }

  Future<void> _pickCheckIn() async {
    final picked = await showDatePicker(
      context: context,
      helpText: 'Check-in date',
      initialDate: _checkIn,
      firstDate: _today,
      lastDate: DateUtils.addDaysToDate(_today, 365),
    );
    if (picked == null || !mounted) return;
    setState(() {
      _checkIn = picked;
      // Check-out must stay at least one night after check-in.
      if (!_checkOut.isAfter(picked)) {
        _checkOut = DateUtils.addDaysToDate(picked, 1);
      }
    });
  }

  Future<void> _pickCheckOut() async {
    final picked = await showDatePicker(
      context: context,
      helpText: 'Check-out date',
      initialDate: _checkOut,
      firstDate: DateUtils.addDaysToDate(_checkIn, 1),
      lastDate: DateUtils.addDaysToDate(_today, 395),
    );
    if (picked == null || !mounted) return;
    setState(() => _checkOut = picked);
  }

  // Every room needs at least one guest.
  void _setRooms(int rooms) => setState(() {
    _rooms = rooms;
    if (_guests < rooms) _guests = rooms;
  });

  void _setGuests(int guests) => setState(() {
    _guests = guests;
    if (_rooms > guests) _rooms = guests;
  });

  void _search() {
    final destination = _destination.text.trim();
    if (destination.isEmpty) {
      setState(() => _destinationMissing = true);
      _destinationFocus.requestFocus();
      return;
    }
    final preferred = _preferredLocation.text.trim();
    widget.onSearch(
      HotelSearchCriteria(
        destination: destination,
        checkIn: _checkIn,
        checkOut: _checkOut,
        rooms: _rooms,
        guests: _guests,
        preferredLocation: preferred.isEmpty ? null : preferred,
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final destination = SearchField(
      // The error replaces the label because suggestions cover the helper.
      label: _destinationMissing
          ? 'Enter a city or destination'
          : 'City or destination',
      helper: 'e.g. Mumbai',
      hasError: _destinationMissing,
      focusNode: _destinationFocus,
      child: _DestinationInput(
        destinations: widget.destinations,
        controller: _destination,
        focusNode: _destinationFocus,
        onSubmitted: _search,
      ),
    );
    final checkIn = SearchField(
      label: 'Check-in',
      value: Formatters.date(_checkIn),
      trailingIcon: Icons.calendar_today_outlined,
      onTap: _pickCheckIn,
    );
    final checkOut = SearchField(
      label: 'Check-out',
      value: Formatters.date(_checkOut),
      trailingIcon: Icons.calendar_today_outlined,
      onTap: _pickCheckOut,
    );
    final rooms = _CountMenu(
      label: 'Rooms',
      unit: 'Room',
      value: _rooms,
      max: _maxRooms,
      onChanged: _setRooms,
    );
    final guests = _CountMenu(
      label: 'Guests',
      unit: 'Guest',
      value: _guests,
      max: _maxGuests,
      onChanged: _setGuests,
    );
    final preferredLocation = SearchField(
      label: 'Preferred location',
      optional: true,
      helper:
          'e.g. quiet place near the beach with a pool, under ₹5,000 · '
          'close to the airport · Bandra',
      focusNode: _preferredLocationFocus,
      child: SearchTextInput(
        controller: _preferredLocation,
        focusNode: _preferredLocationFocus,
        hint: context.isMobile
            ? 'e.g. near the beach'
            : 'Describe it in your own words',
        maxLines: 3,
        onSubmitted: _search,
      ),
    );

    if (context.isMobile) {
      return _PhoneLayout(
        destination: destination,
        checkIn: checkIn,
        checkOut: checkOut,
        rooms: rooms,
        guests: guests,
        preferredLocation: preferredLocation,
        onSearch: _search,
      );
    }

    const gap = SizedBox(width: 14, height: 14);
    Widget pair(Widget first, Widget second) => Row(
      children: [
        Expanded(child: first),
        gap,
        Expanded(child: second),
      ],
    );

    return Container(
      padding: const EdgeInsets.all(24),
      decoration: BoxDecoration(
        color: context.colors.surface,
        borderRadius: BorderRadius.circular(AppTheme.radiusLarge),
        boxShadow: AppTheme.raisedShadow,
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const _PanelHeader(),
          const SizedBox(height: 20),
          if (context.isDesktop)
            Row(
              children: [
                Expanded(flex: 8, child: destination),
                gap,
                Expanded(flex: 5, child: checkIn),
                gap,
                Expanded(flex: 5, child: checkOut),
                gap,
                Expanded(flex: 4, child: rooms),
                gap,
                Expanded(flex: 4, child: guests),
              ],
            )
          else ...[
            destination,
            gap,
            pair(checkIn, checkOut),
            gap,
            pair(rooms, guests),
          ],
          gap,
          preferredLocation,
          const SizedBox(height: 20),
          Align(
            alignment: Alignment.centerRight,
            child: CustomButton(
              label: 'Search Hotels',
              icon: Icons.search_rounded,
              onPressed: _search,
            ),
          ),
        ],
      ),
    );
  }
}

/// One card with hairline dividers; outlined boxes feel cramped on a phone.
class _PhoneLayout extends StatelessWidget {
  const _PhoneLayout({
    required this.destination,
    required this.checkIn,
    required this.checkOut,
    required this.rooms,
    required this.guests,
    required this.preferredLocation,
    required this.onSearch,
  });

  final Widget destination;
  final Widget checkIn;
  final Widget checkOut;
  final Widget rooms;
  final Widget guests;
  final Widget preferredLocation;
  final VoidCallback onSearch;

  @override
  Widget build(BuildContext context) {
    final divider = Divider(
      height: 1,
      indent: 12,
      endIndent: 12,
      color: context.colors.line,
    );
    Widget pair(Widget first, Widget second) => Row(
      children: [
        Expanded(child: first),
        Container(width: 1, height: 40, color: context.colors.line),
        Expanded(child: second),
      ],
    );

    return Container(
      padding: const EdgeInsets.all(8),
      decoration: BoxDecoration(
        color: context.colors.surface,
        borderRadius: BorderRadius.circular(AppTheme.radiusLarge),
        boxShadow: AppTheme.raisedShadow,
      ),
      child: Column(
        children: [
          destination,
          divider,
          pair(checkIn, checkOut),
          divider,
          pair(rooms, guests),
          divider,
          preferredLocation,
          Padding(
            padding: const EdgeInsets.fromLTRB(8, 8, 8, 8),
            child: CustomButton(
              label: 'Search Hotels',
              icon: Icons.search_rounded,
              expand: true,
              onPressed: onSearch,
            ),
          ),
        ],
      ),
    );
  }
}

class _PanelHeader extends StatelessWidget {
  const _PanelHeader();

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      decoration: BoxDecoration(
        border: Border(bottom: BorderSide(color: context.colors.line)),
      ),
      alignment: Alignment.centerLeft,
      child: Container(
        padding: const EdgeInsets.fromLTRB(4, 0, 8, 12),
        decoration: BoxDecoration(
          border: Border(
            bottom: BorderSide(color: context.colors.accent, width: 3),
          ),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.bed_outlined, color: context.colors.primary),
            const SizedBox(width: 10),
            Text(
              'Hotels',
              style: Theme.of(context).textTheme.titleMedium
                  ?.copyWith(color: context.colors.primary),
            ),
          ],
        ),
      ),
    );
  }
}

/// Dropdown for choosing a number from 1 to [max].
class _CountMenu extends StatelessWidget {
  const _CountMenu({
    required this.label,
    required this.unit,
    required this.value,
    required this.max,
    required this.onChanged,
  });

  final String label;
  final String unit;
  final int value;
  final int max;
  final ValueChanged<int> onChanged;

  @override
  Widget build(BuildContext context) {
    return PopupMenuButton<int>(
      tooltip: 'Choose ${label.toLowerCase()}',
      initialValue: value,
      onSelected: onChanged,
      position: PopupMenuPosition.under,
      color: context.colors.surface,
      constraints: const BoxConstraints(minWidth: 140, maxHeight: 320),
      borderRadius: BorderRadius.circular(AppTheme.radiusSmall),
      itemBuilder: (_) => [
        for (var count = 1; count <= max; count++)
          PopupMenuItem(
            value: count,
            child: Text(Formatters.count(count, unit)),
          ),
      ],
      child: SearchField(
        label: label,
        value: Formatters.count(value, unit),
        trailingIcon: Icons.keyboard_arrow_down_rounded,
      ),
    );
  }
}

class _DestinationInput extends StatelessWidget {
  const _DestinationInput({
    required this.destinations,
    required this.controller,
    required this.focusNode,
    required this.onSubmitted,
  });

  final List<String> destinations;
  final TextEditingController controller;
  final FocusNode focusNode;
  final VoidCallback onSubmitted;

  @override
  Widget build(BuildContext context) {
    return RawAutocomplete<String>(
      textEditingController: controller,
      focusNode: focusNode,
      optionsBuilder: (value) {
        final query = value.text.trim().toLowerCase();
        return destinations
            .where(
              (city) =>
                  city.toLowerCase().contains(query) &&
                  city.toLowerCase() != query,
            )
            .take(5);
      },
      fieldViewBuilder: (_, controller, focusNode, _) => SearchTextInput(
        controller: controller,
        focusNode: focusNode,
        hint: 'Where are you staying?',
        onSubmitted: onSubmitted,
      ),
      optionsViewBuilder: (_, onSelected, options) => Align(
        alignment: Alignment.topLeft,
        child: Padding(
          padding: const EdgeInsets.only(top: 8),
          child: Material(
            elevation: 8,
            shadowColor: const Color(0x550D47A1),
            color: context.colors.surface,
            borderRadius: BorderRadius.circular(AppTheme.radiusSmall),
            clipBehavior: Clip.antiAlias,
            child: SizedBox(
              width: 240,
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  for (final city in options)
                    InkWell(
                      onTap: () => onSelected(city),
                      child: Container(
                        height: 48,
                        alignment: Alignment.centerLeft,
                        padding: const EdgeInsets.symmetric(horizontal: 16),
                        child: Text(
                          city,
                          style: Theme.of(context).textTheme.titleSmall,
                        ),
                      ),
                    ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
