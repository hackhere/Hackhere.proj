import 'package:material_ui/material_ui.dart';

import '../../../app/theme.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/constants/app_strings.dart';
import '../../../core/utils/responsive.dart';
import '../../../core/widgets/custom_button.dart';
import '../../../core/widgets/equal_height_grid.dart';
import '../../../core/widgets/sample_data_notice.dart';
import '../../../core/widgets/section_container.dart';
import '../../../core/widgets/section_heading.dart';
import '../../../data/models/offer.dart';
import 'offer_card.dart';

/// Offers with copyable codes. Shows placeholders while loading, an error
/// with Try again, and nothing at all when there are no offers.
class OffersSection extends StatelessWidget {
  const OffersSection({
    super.key,
    required this.offers,
    required this.failed,
    required this.onRetry,
    required this.onViewOffer,
    this.sampleData = false,
  });

  /// Null while loading.
  final List<Offer>? offers;
  final bool failed;
  final VoidCallback onRetry;
  final ValueChanged<Offer> onViewOffer;

  /// Adds the "sample data" notice, when there is no backend.
  final bool sampleData;

  @override
  Widget build(BuildContext context) {
    final offers = this.offers;
    if (!failed && offers != null && offers.isEmpty) {
      return const SizedBox.shrink();
    }
    final List<Widget> cards = offers == null
        ? List.filled(2, const _LoadingCard())
        : [
            for (final offer in offers)
              OfferCard(offer: offer, onView: () => onViewOffer(offer)),
          ];

    return SectionContainer(
      color: context.colors.mist,
      // The hero above already ends in space of the same colour.
      padding: EdgeInsets.only(
        top: context.isMobile ? 12 : 44,
        bottom: context.isMobile ? 64 : 104,
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const SectionHeading(
            title: AppStrings.offersTitle,
            description: AppStrings.offersDescription,
          ),
          if (sampleData) ...[
            const SizedBox(height: 16),
            const SampleDataNotice(),
          ],
          SizedBox(height: context.isMobile ? 28 : 44),
          if (failed)
            _LoadError(onRetry: onRetry)
          else if (context.isMobile)
            _Carousel(cards: cards)
          else
            EqualHeightGrid(
              columns: context.isDesktop ? 2 : 1,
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

/// Stands in for an offer card while offers load.
class _LoadingCard extends StatelessWidget {
  const _LoadingCard();

  @override
  Widget build(BuildContext context) {
    return Semantics(
      label: 'Loading offers',
      child: Container(
        height: context.isMobile ? 340 : 260,
        decoration: BoxDecoration(
          color: context.colors.tint,
          borderRadius: BorderRadius.circular(AppTheme.radiusLarge),
        ),
      ),
    );
  }
}

class _LoadError extends StatelessWidget {
  const _LoadError({required this.onRetry});

  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(24),
      decoration: BoxDecoration(
        color: context.colors.surface,
        borderRadius: BorderRadius.circular(AppTheme.radiusLarge),
      ),
      child: Column(
        children: [
          Icon(Icons.wifi_off_rounded, size: 40, color: context.colors.primary),
          const SizedBox(height: 12),
          Text(
            "We couldn't load offers",
            style: text.titleMedium,
            textAlign: TextAlign.center,
          ),
          const SizedBox(height: 4),
          Text(
            'Check your connection and try again.',
            style: text.bodyMedium?.copyWith(color: context.colors.textMuted),
            textAlign: TextAlign.center,
          ),
          const SizedBox(height: 16),
          CustomButton(label: 'Try again', onPressed: onRetry),
        ],
      ),
    );
  }
}
