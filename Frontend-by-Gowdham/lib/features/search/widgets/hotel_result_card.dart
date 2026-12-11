import 'package:material_ui/material_ui.dart';

import '../../../app/theme.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/utils/amenity_icons.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/utils/responsive.dart';
import '../../../core/widgets/app_image.dart';
import '../../../core/widgets/custom_button.dart';
import '../../../data/models/hotel.dart';

/// One search result: photo above the details on phones, beside them on
/// wider screens.
class HotelResultCard extends StatelessWidget {
  const HotelResultCard({
    super.key,
    required this.hotel,
    required this.nights,
    required this.rooms,
    required this.saved,
    required this.onToggleSaved,
    required this.onView,
  });

  final Hotel hotel;

  /// Null when there are no dates, such as in the wishlist: only the price
  /// per night is shown.
  final int? nights;
  final int rooms;
  final bool saved;
  final VoidCallback onToggleSaved;
  final VoidCallback onView;

  @override
  Widget build(BuildContext context) {
    // Stack keeps the photo's own size out of the card's height.
    final photo = Stack(
      fit: StackFit.expand,
      children: [
        Positioned.fill(
          child: AppImage(hotel.image, semanticLabel: hotel.name),
        ),
        Positioned(
          top: 10,
          right: 10,
          child: IconButton(
            tooltip: saved
                ? 'Remove ${hotel.name} from wishlist'
                : 'Save ${hotel.name} to wishlist',
            isSelected: saved,
            onPressed: onToggleSaved,
            style: IconButton.styleFrom(
              backgroundColor: context.colors.surface,
              foregroundColor: context.colors.ink,
            ),
            icon: const Icon(Icons.favorite_border_rounded),
            selectedIcon: const Icon(
              Icons.favorite_rounded,
              color: Color(0xFFD2493A),
            ),
          ),
        ),
      ],
    );
    final details = _Details(
      hotel: hotel,
      nights: nights,
      rooms: rooms,
      onView: onView,
    );

    return Material(
      color: context.colors.surface,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(AppTheme.radiusLarge),
      ),
      clipBehavior: Clip.antiAlias,
      elevation: 0,
      child: context.isMobile
          ? Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                SizedBox(height: 190, child: photo),
                details,
              ],
            )
          : IntrinsicHeight(
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  SizedBox(width: 260, child: photo),
                  Expanded(child: details),
                ],
              ),
            ),
    );
  }
}

class _Details extends StatelessWidget {
  const _Details({
    required this.hotel,
    required this.nights,
    required this.rooms,
    required this.onView,
  });

  final Hotel hotel;
  final int? nights;
  final int rooms;
  final VoidCallback onView;

  static String _ratingWord(double rating) => switch (rating) {
    >= 4.7 => 'Exceptional',
    >= 4.5 => 'Excellent',
    >= 4.0 => 'Very good',
    _ => 'Good',
  };

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final muted = text.bodySmall?.copyWith(color: context.colors.textMuted);
    final nights = this.nights;

    final info = Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(hotel.name, style: text.titleLarge),
        const SizedBox(height: 4),
        Row(
          children: [
            Icon(
              Icons.place_outlined,
              size: 16,
              color: context.colors.textMuted,
            ),
            const SizedBox(width: 4),
            Flexible(child: Text('${hotel.area}, ${hotel.city}', style: muted)),
          ],
        ),
        if (hotel.nearby case final nearby?) ...[
          const SizedBox(height: 4),
          Row(
            children: [
              Icon(
                Icons.near_me_outlined,
                size: 16,
                color: context.colors.textMuted,
              ),
              const SizedBox(width: 4),
              Flexible(
                child: Text(
                  '${nearby.distanceKm.toStringAsFixed(1)} km from '
                  '${nearby.name}',
                  style: muted,
                ),
              ),
            ],
          ),
        ],
        const SizedBox(height: 10),
        Row(
          children: [
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
              decoration: BoxDecoration(
                color: context.colors.primaryFill,
                borderRadius: BorderRadius.circular(6),
              ),
              child: Text(
                hotel.rating.toStringAsFixed(1),
                style: text.labelMedium?.copyWith(color: Colors.white),
              ),
            ),
            const SizedBox(width: 8),
            Flexible(
              child: Text.rich(
                TextSpan(
                  text: _ratingWord(hotel.rating),
                  style: text.labelMedium,
                  children: [
                    TextSpan(
                      text:
                          ' · ${Formatters.count(hotel.reviewCount, 'review')}',
                      style: muted,
                    ),
                  ],
                ),
              ),
            ),
          ],
        ),
        const SizedBox(height: 12),
        Wrap(
          spacing: 12,
          runSpacing: 6,
          children: [
            for (final amenity in hotel.amenities)
              Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Icon(amenity.icon, size: 16, color: context.colors.textMuted),
                  const SizedBox(width: 4),
                  Text(amenity.label, style: muted),
                ],
              ),
          ],
        ),
      ],
    );
    final price = Column(
      crossAxisAlignment: context.isMobile
          ? CrossAxisAlignment.start
          : CrossAxisAlignment.end,
      mainAxisAlignment: MainAxisAlignment.end,
      children: [
        Text.rich(
          TextSpan(
            text: Formatters.inr(hotel.pricePerNight),
            style: text.titleLarge,
            children: [TextSpan(text: ' /night', style: muted)],
          ),
        ),
        if (nights != null)
          Text(
            '${Formatters.inr(hotel.pricePerNight * nights * rooms)} for '
            '${Formatters.count(nights, 'night')}'
            '${rooms > 1 ? ', ${Formatters.count(rooms, 'room')}' : ''}',
            style: muted,
          ),
        const SizedBox(height: 12),
        CustomButton(
          label: 'View Hotel',
          compact: true,
          expand: context.isMobile,
          onPressed: onView,
        ),
      ],
    );

    return Padding(
      padding: const EdgeInsets.all(18),
      child: context.isMobile
          ? Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [info, const SizedBox(height: 16), price],
            )
          : Row(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Expanded(child: info),
                const SizedBox(width: 16),
                price,
              ],
            ),
    );
  }
}
