import 'package:material_ui/material_ui.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/utils/amenity_icons.dart';
import '../../../core/utils/formatters.dart';
import '../../../data/models/hotel_details.dart';

/// Name, place, rating and price, under the photos.
class HotelHeader extends StatelessWidget {
  const HotelHeader({super.key, required this.details, required this.hasDates});

  final HotelDetails details;
  final bool hasDates;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final hotel = details.hotel;
    return Wrap(
      spacing: 24,
      runSpacing: 16,
      alignment: WrapAlignment.spaceBetween,
      crossAxisAlignment: WrapCrossAlignment.end,
      children: [
        Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(hotel.name, style: text.headlineMedium),
            const SizedBox(height: 6),
            Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                Icon(
                  Icons.place_outlined,
                  size: 18,
                  color: context.colors.textMuted,
                ),
                const SizedBox(width: 4),
                Flexible(
                  child: Text(
                    '${hotel.area}, ${hotel.city}',
                    style: text.bodyMedium?.copyWith(
                      color: context.colors.textMuted,
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 10),
            Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Icon(Icons.star_rounded, size: 20, color: Colors.amber),
                const SizedBox(width: 4),
                Text(hotel.rating.toStringAsFixed(1), style: text.titleSmall),
                const SizedBox(width: 6),
                Flexible(
                  child: Text(
                    '· ${_thousands(hotel.reviewCount)} ratings',
                    style: text.bodyMedium?.copyWith(
                      color: context.colors.textMuted,
                    ),
                  ),
                ),
              ],
            ),
          ],
        ),
        Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              hasDates ? 'From, for your dates' : 'Usual price from',
              style: text.bodySmall?.copyWith(color: context.colors.textMuted),
            ),
            Text(
              Formatters.inr(hotel.pricePerNight),
              style: text.headlineSmall?.copyWith(
                color: context.colors.primary,
              ),
            ),
            Text(
              'per night, one room',
              style: text.bodySmall?.copyWith(color: context.colors.textMuted),
            ),
          ],
        ),
      ],
    );
  }
}

/// Description, amenities, check-in times and house rules.
class HotelAbout extends StatelessWidget {
  const HotelAbout({super.key, required this.details});

  final HotelDetails details;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final amenities = details.hotel.amenities;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        for (final paragraph in details.description.split('\n'))
          if (paragraph.trim().isNotEmpty)
            Padding(
              padding: const EdgeInsets.only(bottom: 8),
              child: Text(paragraph.trim(), style: text.bodyLarge),
            ),
        if (amenities.isNotEmpty) ...[
          const SizedBox(height: 12),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              for (final amenity in amenities)
                Chip(
                  avatar: Icon(
                    amenity.icon,
                    size: 18,
                    color: context.colors.primary,
                  ),
                  label: Text(amenity.label),
                  backgroundColor: context.colors.tint,
                  side: BorderSide.none,
                  shape: const StadiumBorder(),
                ),
            ],
          ),
        ],
        const SizedBox(height: 20),
        Wrap(
          spacing: 12,
          runSpacing: 12,
          children: [
            _TimeTile(
              icon: Icons.login_rounded,
              label: 'Check-in from',
              time: details.checkInTime,
            ),
            _TimeTile(
              icon: Icons.logout_rounded,
              label: 'Check-out by',
              time: details.checkOutTime,
            ),
          ],
        ),
        if (details.policies.isNotEmpty) ...[
          const SizedBox(height: 20),
          Text('House rules', style: text.titleMedium),
          const SizedBox(height: 8),
          for (final rule in details.policies)
            Padding(
              padding: const EdgeInsets.only(bottom: 6),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Padding(
                    padding: const EdgeInsets.only(top: 2),
                    child: Icon(
                      Icons.check_circle_outline_rounded,
                      size: 18,
                      color: context.colors.primary,
                    ),
                  ),
                  const SizedBox(width: 8),
                  Expanded(child: Text(rule, style: text.bodyMedium)),
                ],
              ),
            ),
        ],
      ],
    );
  }
}

class _TimeTile extends StatelessWidget {
  const _TimeTile({
    required this.icon,
    required this.label,
    required this.time,
  });

  final IconData icon;
  final String label;
  final String time;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
      decoration: BoxDecoration(
        color: context.colors.surface,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: context.colors.line),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 20, color: context.colors.primary),
          const SizedBox(width: 10),
          Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                label,
                style: text.bodySmall?.copyWith(
                  color: context.colors.textMuted,
                ),
              ),
              Text(time, style: text.titleSmall),
            ],
          ),
        ],
      ),
    );
  }
}

/// 2310 -> 2,310 (Indian grouping, as prices use).
String _thousands(int value) => Formatters.inr(value).replaceFirst('₹', '');
