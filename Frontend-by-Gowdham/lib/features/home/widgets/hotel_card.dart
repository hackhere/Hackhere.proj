import 'package:material_ui/material_ui.dart';

import '../../../app/theme.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/utils/hotel_icons.dart';
import '../../../core/widgets/app_image.dart';
import '../../../core/widgets/custom_button.dart';
import '../../../core/widgets/hover_builder.dart';
import '../../../data/models/hotel.dart';

class HotelCard extends StatelessWidget {
  const HotelCard({
    super.key,
    required this.hotel,
    required this.isFavourite,
    required this.onToggleFavourite,
    required this.onView,
  });

  final Hotel hotel;
  final bool isFavourite;
  final VoidCallback onToggleFavourite;
  final VoidCallback onView;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final muted = text.bodySmall?.copyWith(color: AppColors.textMuted);

    return HoverBuilder(
      builder: (context, hovered) => AnimatedContainer(
        duration: const Duration(milliseconds: 220),
        decoration: BoxDecoration(
          color: AppColors.surface,
          borderRadius: BorderRadius.circular(AppTheme.radiusLarge),
          boxShadow: hovered ? AppTheme.raisedShadow : AppTheme.softShadow,
        ),
        clipBehavior: Clip.antiAlias,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            SizedBox(
              height: 210,
              width: double.infinity,
              child: Stack(
                fit: StackFit.expand,
                children: [
                  ClipRect(
                    child: AnimatedScale(
                      scale: hovered ? 1.05 : 1,
                      duration: const Duration(milliseconds: 400),
                      curve: Curves.easeOut,
                      child: AppImage(hotel.image, semanticLabel: hotel.name),
                    ),
                  ),
                  Positioned(
                    top: 10,
                    right: 10,
                    child: IconButton(
                      tooltip: isFavourite
                          ? 'Remove ${hotel.name} from favourites'
                          : 'Save ${hotel.name} to favourites',
                      isSelected: isFavourite,
                      onPressed: onToggleFavourite,
                      style: IconButton.styleFrom(
                        backgroundColor: AppColors.surface,
                        foregroundColor: AppColors.ink,
                        fixedSize: const Size(44, 44),
                      ),
                      icon: const Icon(Icons.favorite_border_rounded),
                      selectedIcon: const Icon(
                        Icons.favorite_rounded,
                        color: AppColors.favourite,
                      ),
                    ),
                  ),
                ],
              ),
            ),
            Expanded(
              child: Padding(
                padding: const EdgeInsets.all(18),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(hotel.name, style: text.titleLarge),
                    const SizedBox(height: 4),
                    Text('${hotel.area}, ${hotel.city}', style: muted),
                    const SizedBox(height: 10),
                    Row(
                      children: [
                        const Icon(
                          Icons.star_rounded,
                          size: 20,
                          color: AppColors.accent,
                        ),
                        const SizedBox(width: 4),
                        Text('${hotel.rating}', style: text.labelMedium),
                        const SizedBox(width: 6),
                        Flexible(
                          child: Text(
                            '(${Formatters.number(hotel.reviewCount)} reviews)',
                            style: muted,
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 14),
                    Wrap(
                      spacing: 12,
                      runSpacing: 8,
                      children: [
                        for (final amenity in hotel.amenities)
                          Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              Icon(
                                amenity.icon,
                                size: 17,
                                color: AppColors.textMuted,
                              ),
                              const SizedBox(width: 5),
                              Text(amenity.label, style: muted),
                            ],
                          ),
                      ],
                    ),
                    const SizedBox(height: 18),
                    const Spacer(),
                    Text.rich(
                      TextSpan(
                        text: Formatters.inr(hotel.pricePerNight),
                        style: text.titleLarge,
                        children: [TextSpan(text: '  per night', style: muted)],
                      ),
                    ),
                    const SizedBox(height: 14),
                    CustomButton(
                      label: 'View Hotel',
                      style: CustomButtonStyle.outline,
                      compact: true,
                      expand: true,
                      onPressed: onView,
                    ),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
