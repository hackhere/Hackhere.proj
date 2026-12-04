import 'package:material_ui/material_ui.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/utils/amenity_icons.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/widgets/custom_button.dart';
import '../../../data/models/hotel.dart';
import '../../../data/models/hotel_search_query.dart';

/// Price, rating and amenity filters. Beside the results on desktop, and in
/// [FilterSheet] on phones and tablets.
class FilterPanel extends StatelessWidget {
  const FilterPanel({
    super.key,
    required this.filters,
    required this.onChanged,
  });

  /// The slider's top value stands for "any price".
  static const _priceMin = 2000.0;
  static const _priceMax = 15000.0;
  static const _ratings = [null, 4.0, 4.5];

  final HotelFilters filters;
  final ValueChanged<HotelFilters> onChanged;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final price = filters.maxPrice?.toDouble() ?? _priceMax;

    Widget heading(String label) => Padding(
      padding: const EdgeInsets.only(top: 24, bottom: 10),
      child: Text(label, style: text.titleSmall),
    );

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            Expanded(child: Text('Filters', style: text.titleLarge)),
            if (filters.activeCount > 0)
              TextButton(
                onPressed: () => onChanged(const HotelFilters()),
                child: const Text('Clear all'),
              ),
          ],
        ),
        heading('Price per night'),
        Text(
          filters.maxPrice == null
              ? 'Any price'
              : 'Up to ${Formatters.inr(filters.maxPrice!)}',
          style: text.bodyMedium?.copyWith(color: context.colors.textMuted),
        ),
        Slider(
          value: price,
          min: _priceMin,
          max: _priceMax,
          divisions: ((_priceMax - _priceMin) / 500).round(),
          label: price == _priceMax ? 'Any' : Formatters.inr(price),
          semanticFormatterCallback: (value) =>
              value == _priceMax ? 'Any price' : Formatters.inr(value),
          onChanged: (value) => onChanged(
            HotelFilters(
              maxPrice: value == _priceMax ? null : value.round(),
              minRating: filters.minRating,
              amenities: filters.amenities,
            ),
          ),
        ),
        heading('Guest rating'),
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            for (final rating in _ratings)
              ChoiceChip(
                label: Text(rating == null ? 'Any' : '$rating+'),
                selected: filters.minRating == rating,
                showCheckmark: false,
                onSelected: (_) => onChanged(
                  HotelFilters(
                    maxPrice: filters.maxPrice,
                    minRating: rating,
                    amenities: filters.amenities,
                  ),
                ),
              ),
          ],
        ),
        heading('Amenities'),
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            for (final amenity in HotelAmenity.values)
              FilterChip(
                avatar: Icon(amenity.icon, size: 18),
                label: Text(amenity.label),
                selected: filters.amenities.contains(amenity),
                showCheckmark: false,
                onSelected: (on) => onChanged(
                  HotelFilters(
                    maxPrice: filters.maxPrice,
                    minRating: filters.minRating,
                    amenities: on
                        ? {...filters.amenities, amenity}
                        : ({...filters.amenities}..remove(amenity)),
                  ),
                ),
              ),
          ],
        ),
      ],
    );
  }
}

/// [FilterPanel] in a bottom sheet. Closes with the chosen filters when the
/// user taps Show results.
class FilterSheet extends StatefulWidget {
  const FilterSheet({super.key, required this.initial});

  final HotelFilters initial;

  @override
  State<FilterSheet> createState() => _FilterSheetState();
}

class _FilterSheetState extends State<FilterSheet> {
  late HotelFilters _filters = widget.initial;

  @override
  Widget build(BuildContext context) {
    return SafeArea(
      child: ConstrainedBox(
        constraints: BoxConstraints(
          maxHeight: MediaQuery.sizeOf(context).height * 0.85,
        ),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Flexible(
              child: SingleChildScrollView(
                padding: const EdgeInsets.fromLTRB(24, 0, 24, 16),
                child: FilterPanel(
                  filters: _filters,
                  onChanged: (filters) => setState(() => _filters = filters),
                ),
              ),
            ),
            Padding(
              padding: const EdgeInsets.fromLTRB(24, 8, 24, 16),
              child: CustomButton(
                label: 'Show results',
                expand: true,
                onPressed: () => Navigator.pop(context, _filters),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
