import 'package:material_ui/material_ui.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/constants/app_strings.dart';
import '../../../core/utils/responsive.dart';
import '../../../core/widgets/custom_button.dart';
import '../../../core/widgets/equal_height_grid.dart';
import '../../../core/widgets/section_container.dart';
import '../../../core/widgets/section_heading.dart';
import '../../../data/models/hotel.dart';
import 'hotel_card.dart';

class FeaturedHotelsSection extends StatefulWidget {
  const FeaturedHotelsSection({
    super.key,
    required this.hotels,
    required this.onViewHotel,
    required this.onViewAll,
  });

  final List<Hotel> hotels;
  final ValueChanged<Hotel> onViewHotel;
  final VoidCallback onViewAll;

  @override
  State<FeaturedHotelsSection> createState() => _FeaturedHotelsSectionState();
}

class _FeaturedHotelsSectionState extends State<FeaturedHotelsSection> {
  final Set<String> _favouriteIds = {};

  void _toggleFavourite(String id) {
    setState(() {
      if (!_favouriteIds.remove(id)) _favouriteIds.add(id);
    });
  }

  @override
  Widget build(BuildContext context) {
    final cards = [
      for (final hotel in widget.hotels)
        HotelCard(
          hotel: hotel,
          isFavourite: _favouriteIds.contains(hotel.id),
          onToggleFavourite: () => _toggleFavourite(hotel.id),
          onView: () => widget.onViewHotel(hotel),
        ),
    ];
    const heading = SectionHeading(
      title: AppStrings.featuredTitle,
      description: AppStrings.featuredDescription,
    );
    final viewAll = CustomButton(
      label: AppStrings.featuredCta,
      expand: context.isMobile,
      onPressed: widget.onViewAll,
    );

    return SectionContainer(
      color: AppColors.mist,
      // The hero above already ends in space of the same colour.
      padding: EdgeInsets.only(
        top: context.isMobile ? 12 : 44,
        bottom: context.isMobile ? 64 : 104,
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (context.isMobile)
            heading
          else
            Row(
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                const Expanded(child: heading),
                const SizedBox(width: 24),
                viewAll,
              ],
            ),
          SizedBox(height: context.isMobile ? 28 : 44),
          if (context.isMobile) ...[
            _Carousel(cards: cards),
            const SizedBox(height: 28),
            viewAll,
          ] else
            EqualHeightGrid(
              columns: context.isDesktop ? 4 : 2,
              children: cards,
            ),
        ],
      ),
    );
  }
}

/// Swipeable row that keeps the next card peeking in from the right.
class _Carousel extends StatelessWidget {
  const _Carousel({required this.cards});

  final List<Widget> cards;

  @override
  Widget build(BuildContext context) {
    final cardWidth = (context.screenWidth * 0.76).clamp(240.0, 320.0);
    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      clipBehavior: Clip.none,
      child: IntrinsicHeight(
        child: Row(
          spacing: 16,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            for (final card in cards) SizedBox(width: cardWidth, child: card),
          ],
        ),
      ),
    );
  }
}
