import 'package:material_ui/material_ui.dart';

import '../../../app/theme.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/utils/responsive.dart';
import '../../../core/widgets/app_image.dart';
import '../../../core/widgets/section_container.dart';
import '../../../core/widgets/section_heading.dart';
import '../../../data/models/hotel.dart';
import '../popular_cities.dart';

/// Space between homepage sections.
EdgeInsets _sectionPadding(BuildContext context) =>
    EdgeInsets.symmetric(vertical: context.isMobile ? 28 : 56);

/// A row of cards that scrolls sideways, with the page's side margins.
class _Carousel extends StatelessWidget {
  const _Carousel({
    required this.height,
    required this.itemWidth,
    required this.children,
  });

  final double height;
  final double itemWidth;
  final List<Widget> children;

  @override
  Widget build(BuildContext context) => SizedBox(
    height: height,
    child: ListView.separated(
      scrollDirection: Axis.horizontal,
      clipBehavior: Clip.none,
      itemCount: children.length,
      separatorBuilder: (_, _) => const SizedBox(width: 14),
      itemBuilder: (_, i) => SizedBox(width: itemWidth, child: children[i]),
    ),
  );
}

/// Cities with hotels: photo, how many stays and the lowest price.
class DestinationsSection extends StatelessWidget {
  const DestinationsSection({
    super.key,
    required this.hotels,
    required this.onOpenCity,
  });

  /// Null while loading.
  final List<Hotel>? hotels;
  final ValueChanged<String> onOpenCity;

  @override
  Widget build(BuildContext context) {
    final hotels = this.hotels;
    if (hotels != null && hotels.isEmpty) return const SizedBox.shrink();

    return SectionContainer(
      color: context.colors.mist,
      padding: _sectionPadding(context),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const SectionHeading(
            title: 'Popular destinations',
            description: 'Beaches, hill towns and big cities across India.',
          ),
          const SizedBox(height: 20),
          _Carousel(
            height: 190,
            itemWidth: context.isMobile ? 150 : 200,
            children: hotels == null
                ? List.filled(4, const _Placeholder())
                : [
                    for (final city in PopularCity.rank(hotels))
                      _CityCard(city: city, onTap: () => onOpenCity(city.name)),
                  ],
          ),
        ],
      ),
    );
  }
}

class _CityCard extends StatelessWidget {
  const _CityCard({required this.city, required this.onTap});

  final PopularCity city;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Material(
      clipBehavior: Clip.antiAlias,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(AppTheme.radiusLarge),
      ),
      child: InkWell(
        onTap: onTap,
        child: Stack(
          fit: StackFit.expand,
          children: [
            AppImage(city.photo, semanticLabel: city.name),
            const DecoratedBox(
              decoration: BoxDecoration(
                gradient: LinearGradient(
                  begin: Alignment.topCenter,
                  end: Alignment.bottomCenter,
                  colors: [Color(0x00000000), Color(0xCC000000)],
                  stops: [0.4, 1],
                ),
              ),
            ),
            Positioned(
              left: 14,
              right: 14,
              bottom: 12,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    city.name,
                    style: text.titleLarge?.copyWith(color: Colors.white),
                  ),
                  Text(
                    '${city.stays} · from ${city.lowestPrice}',
                    style: text.bodySmall?.copyWith(color: Colors.white),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// The best-rated hotels, as a row of cards.
class TopStaysSection extends StatelessWidget {
  const TopStaysSection({
    super.key,
    required this.hotels,
    required this.onOpenHotel,
    required this.onSeeAll,
  });

  /// Null while loading.
  final List<Hotel>? hotels;
  final ValueChanged<Hotel> onOpenHotel;
  final VoidCallback onSeeAll;

  @override
  Widget build(BuildContext context) {
    final hotels = this.hotels;
    if (hotels != null && hotels.isEmpty) return const SizedBox.shrink();
    final top = [...?hotels]..sort((a, b) => b.rating.compareTo(a.rating));
    return SectionContainer(
      color: context.colors.mist,
      padding: _sectionPadding(context),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.end,
            children: [
              const Expanded(
                child: SectionHeading(
                  title: 'Top-rated stays',
                  description: 'Loved by guests, with prices for tomorrow.',
                ),
              ),
              TextButton(onPressed: onSeeAll, child: const Text('See all')),
            ],
          ),
          const SizedBox(height: 20),
          _Carousel(
            height: 290,
            itemWidth: context.isMobile ? 230 : 270,
            children: hotels == null
                ? List.filled(3, const _Placeholder())
                : [
                    for (final hotel in top.take(8))
                      _StayCard(hotel: hotel, onTap: () => onOpenHotel(hotel)),
                  ],
          ),
        ],
      ),
    );
  }
}

class _StayCard extends StatelessWidget {
  const _StayCard({required this.hotel, required this.onTap});

  final Hotel hotel;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final muted = text.bodySmall?.copyWith(color: context.colors.textMuted);
    return Material(
      color: context.colors.surface,
      clipBehavior: Clip.antiAlias,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(AppTheme.radiusLarge),
      ),
      child: InkWell(
        onTap: onTap,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Expanded(
              child: SizedBox(
                width: double.infinity,
                child: AppImage(hotel.image, semanticLabel: hotel.name),
              ),
            ),
            Padding(
              padding: const EdgeInsets.fromLTRB(14, 12, 14, 12),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    hotel.name,
                    style: text.titleMedium,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                  ),
                  const SizedBox(height: 2),
                  Text(
                    '${hotel.area}, ${hotel.city}',
                    style: muted,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                  ),
                  const SizedBox(height: 10),
                  Row(
                    children: [
                      Container(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 7,
                          vertical: 2,
                        ),
                        decoration: BoxDecoration(
                          color: context.colors.primary,
                          borderRadius: BorderRadius.circular(6),
                        ),
                        child: Text(
                          hotel.rating.toStringAsFixed(1),
                          style: text.labelMedium?.copyWith(
                            color: Colors.white,
                          ),
                        ),
                      ),
                      const SizedBox(width: 6),
                      Expanded(
                        child: Text(
                          Formatters.count(hotel.reviewCount, 'review'),
                          style: muted,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 6),
                  Text.rich(
                    TextSpan(
                      children: [
                        TextSpan(
                          text: Formatters.inr(hotel.pricePerNight),
                          style: text.titleSmall,
                        ),
                        TextSpan(text: ' / night', style: muted),
                      ],
                    ),
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// What the app shows before booking: 360° photos, 3D rooms and the floor
/// plan.
class ExploreFeaturesSection extends StatelessWidget {
  const ExploreFeaturesSection({super.key, required this.onExplore});

  final VoidCallback onExplore;

  static const _features = [
    (
      icon: Icons.threesixty_rounded,
      title: '360° photos',
      body: 'Look all around the lobby, the pool and the rooms.',
    ),
    (
      icon: Icons.view_in_ar_rounded,
      title: '3D rooms',
      body: 'Turn a room around and see how it is laid out.',
    ),
    (
      icon: Icons.meeting_room_outlined,
      title: 'Pick your room',
      body: 'Choose the exact room number on the floor plan.',
    ),
    (
      icon: Icons.verified_outlined,
      title: 'Clear prices',
      body: 'Every night, offer and tax shown before you book.',
    ),
  ];

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final columns = context.isMobile ? 2 : 4;
    return SectionContainer(
      color: context.colors.surface,
      padding: EdgeInsets.symmetric(vertical: context.isMobile ? 36 : 64),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const SectionHeading(
            title: 'See it before you book',
            description: 'No more surprises at check-in.',
          ),
          const SizedBox(height: 20),
          LayoutBuilder(
            builder: (context, constraints) {
              const gap = 12.0;
              final width =
                  ((constraints.maxWidth - gap * (columns - 1)) / columns)
                      .clamp(0.0, double.infinity);
              return Wrap(
                spacing: gap,
                runSpacing: gap,
                children: [
                  for (final feature in _features)
                    SizedBox(
                      width: width,
                      child: Material(
                        color: context.colors.tint,
                        clipBehavior: Clip.antiAlias,
                        shape: RoundedRectangleBorder(
                          borderRadius: BorderRadius.circular(
                            AppTheme.radiusSmall,
                          ),
                        ),
                        child: InkWell(
                          onTap: onExplore,
                          child: Padding(
                            padding: const EdgeInsets.all(14),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Icon(
                                  feature.icon,
                                  color: context.colors.primary,
                                  size: 28,
                                ),
                                const SizedBox(height: 10),
                                Text(feature.title, style: text.titleSmall),
                                const SizedBox(height: 4),
                                Text(
                                  feature.body,
                                  style: text.bodySmall?.copyWith(
                                    color: context.colors.textMuted,
                                  ),
                                ),
                              ],
                            ),
                          ),
                        ),
                      ),
                    ),
                ],
              );
            },
          ),
        ],
      ),
    );
  }
}

/// Invites the guest to plan a trip with the AI assistant.
class AiPlannerSection extends StatelessWidget {
  const AiPlannerSection({super.key, required this.onOpenChat});

  final VoidCallback onOpenChat;

  static const _ideas = [
    'Plan 3 days in Goa',
    'Beach stay under ₹8,000',
    'Weekend in Bangalore for 4',
  ];

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return SectionContainer(
      color: context.colors.mist,
      padding: _sectionPadding(context),
      child: Container(
        padding: const EdgeInsets.all(22),
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(AppTheme.radiusLarge),
          gradient: LinearGradient(
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
            colors: [context.colors.primary, context.colors.accent],
          ),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                const Icon(
                  Icons.auto_awesome_rounded,
                  color: Colors.white,
                  size: 26,
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: Text(
                    'Plan your trip with AI',
                    style: text.titleLarge?.copyWith(color: Colors.white),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 8),
            Text(
              'Tell it where, when and your budget. It suggests stays that '
              'fit, plans your days and answers any question about a hotel.',
              style: text.bodyMedium?.copyWith(color: Colors.white),
            ),
            const SizedBox(height: 16),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                for (final idea in _ideas)
                  ActionChip(
                    label: Text(idea),
                    onPressed: onOpenChat,
                    backgroundColor: Colors.white,
                    side: BorderSide.none,
                    labelStyle: text.labelMedium?.copyWith(
                      color: context.colors.primary,
                    ),
                  ),
              ],
            ),
            const SizedBox(height: 16),
            FilledButton.icon(
              onPressed: onOpenChat,
              style: FilledButton.styleFrom(
                backgroundColor: Colors.white,
                foregroundColor: context.colors.primary,
              ),
              icon: const Icon(Icons.chat_bubble_outline_rounded),
              label: const Text('Start planning'),
            ),
          ],
        ),
      ),
    );
  }
}

class _Placeholder extends StatelessWidget {
  const _Placeholder();

  @override
  Widget build(BuildContext context) => DecoratedBox(
    decoration: BoxDecoration(
      color: context.colors.line,
      borderRadius: BorderRadius.circular(AppTheme.radiusLarge),
    ),
  );
}
