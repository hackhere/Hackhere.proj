import 'package:material_ui/material_ui.dart';

import '../../../core/utils/formatters.dart';
import '../../../core/widgets/custom_button.dart';
import '../room_filters.dart';

/// Sort order, price limit, room size and availability. Returns the new
/// filters, or null if dismissed.
class RoomFilterSheet extends StatefulWidget {
  const RoomFilterSheet({
    super.key,
    required this.initial,
    required this.lowestPrice,
    required this.highestPrice,
    required this.largestRoom,
    required this.hasDates,
  });

  final RoomFilters initial;
  final int lowestPrice;
  final int highestPrice;

  /// The most guests any room sleeps.
  final int largestRoom;
  final bool hasDates;

  @override
  State<RoomFilterSheet> createState() => _RoomFilterSheetState();
}

class _RoomFilterSheetState extends State<RoomFilterSheet> {
  late RoomFilters _filters = widget.initial;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final low = widget.lowestPrice.toDouble();
    final high = widget.highestPrice.toDouble();
    final canLimitPrice = high > low;
    final maxPrice = (_filters.maxPrice?.toDouble() ?? high).clamp(low, high);

    return SafeArea(
      child: SingleChildScrollView(
        padding: const EdgeInsets.fromLTRB(24, 0, 24, 24),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Filter rooms', style: text.titleLarge),
            const SizedBox(height: 20),
            Text('Sort by', style: text.titleSmall),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                for (final sort in RoomSort.values)
                  ChoiceChip(
                    label: Text(sort.label),
                    selected: _filters.sort == sort,
                    onSelected: (_) => setState(
                      () => _filters = _filters.copyWith(sort: sort),
                    ),
                  ),
              ],
            ),
            if (canLimitPrice) ...[
              const SizedBox(height: 24),
              Text(
                'Price per night: up to ${Formatters.inr(maxPrice)}',
                style: text.titleSmall,
              ),
              Slider(
                min: low,
                max: high,
                value: maxPrice,
                label: Formatters.inr(maxPrice),
                onChanged: (value) => setState(
                  () => _filters = _filters.copyWith(
                    // At the top of the range there is no limit.
                    maxPrice: () => value >= high ? null : value.round(),
                  ),
                ),
              ),
            ],
            if (widget.largestRoom > 1) ...[
              const SizedBox(height: 16),
              Text('Sleeps at least', style: text.titleSmall),
              const SizedBox(height: 8),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: [
                  for (var guests = 1; guests <= widget.largestRoom; guests++)
                    ChoiceChip(
                      label: Text(
                        guests == 1 ? 'Any' : Formatters.count(guests, 'guest'),
                      ),
                      selected: _filters.minGuests == guests,
                      onSelected: (_) => setState(
                        () => _filters = _filters.copyWith(minGuests: guests),
                      ),
                    ),
                ],
              ),
            ],
            if (widget.hasDates) ...[
              const SizedBox(height: 16),
              SwitchListTile(
                contentPadding: EdgeInsets.zero,
                title: const Text('Only rooms free for my dates'),
                value: _filters.availableOnly,
                onChanged: (on) => setState(
                  () => _filters = _filters.copyWith(availableOnly: on),
                ),
              ),
            ],
            const SizedBox(height: 24),
            Row(
              children: [
                TextButton(
                  onPressed: () => setState(
                    // Keeps the buttons along the top; clears the sheet.
                    () => _filters = RoomFilters(
                      inclusions: _filters.inclusions,
                      freeCancellation: _filters.freeCancellation,
                    ),
                  ),
                  child: const Text('Reset'),
                ),
                const Spacer(),
                CustomButton(
                  label: 'Show rooms',
                  onPressed: () => Navigator.of(context).pop(_filters),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
