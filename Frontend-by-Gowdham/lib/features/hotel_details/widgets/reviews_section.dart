import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/utils/formatters.dart';
import '../../../data/models/hotel_details.dart';
import 'details_section.dart';

/// The rating summary and written reviews. Loads on its own, so a slow or
/// failed load never blocks the rest of the page.
class ReviewsSection extends StatefulWidget {
  const ReviewsSection({super.key, required this.onLoad});

  final Future<HotelReviews> Function() onLoad;

  @override
  State<ReviewsSection> createState() => _ReviewsSectionState();
}

class _ReviewsSectionState extends State<ReviewsSection> {
  late Future<HotelReviews> _reviews = widget.onLoad();

  static final _month = DateFormat('MMMM yyyy');

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return FutureBuilder(
      future: _reviews,
      builder: (context, snapshot) {
        if (snapshot.hasError) {
          return DetailsPanel(
            child: Row(
              children: [
                Expanded(
                  child: Text(
                    "We couldn't load the reviews.",
                    style: text.bodyMedium,
                  ),
                ),
                TextButton(
                  onPressed: () => setState(() {
                    _reviews = widget.onLoad();
                  }),
                  child: const Text('Try again'),
                ),
              ],
            ),
          );
        }
        final reviews = snapshot.data;
        if (reviews == null) {
          return const Padding(
            padding: EdgeInsets.all(16),
            child: Center(child: CircularProgressIndicator()),
          );
        }
        return Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Text(
                  reviews.rating.toStringAsFixed(1),
                  style: text.displaySmall,
                ),
                const SizedBox(width: 12),
                Flexible(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      _Stars(reviews.rating),
                      Text(
                        'From ${Formatters.count(reviews.reviewCount, 'rating')}',
                        style: text.bodyMedium?.copyWith(
                          color: context.colors.textMuted,
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
            const SizedBox(height: 16),
            if (reviews.reviews.isEmpty)
              DetailsPanel(
                child: Row(
                  children: [
                    Icon(
                      Icons.rate_review_outlined,
                      color: context.colors.primary,
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text('No reviews yet', style: text.titleSmall),
                          Text(
                            'Written reviews appear here after guests stay.',
                            style: text.bodyMedium?.copyWith(
                              color: context.colors.textMuted,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
              )
            else
              Column(
                spacing: 12,
                children: [
                  for (final review in reviews.reviews)
                    DetailsPanel(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Row(
                            children: [
                              Expanded(
                                child: Text(
                                  review.authorName,
                                  style: text.titleSmall,
                                ),
                              ),
                              _Stars(review.rating.toDouble(), size: 16),
                            ],
                          ),
                          Text(
                            'Stayed in ${_month.format(review.stayedIn)}',
                            style: text.bodySmall?.copyWith(
                              color: context.colors.textMuted,
                            ),
                          ),
                          const SizedBox(height: 8),
                          Text(review.text, style: text.bodyMedium),
                        ],
                      ),
                    ),
                ],
              ),
          ],
        );
      },
    );
  }
}

class _Stars extends StatelessWidget {
  const _Stars(this.rating, {this.size = 20});

  final double rating;
  final double size;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      label: '${rating.toStringAsFixed(1)} out of 5',
      child: ExcludeSemantics(
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            for (var star = 1; star <= 5; star++)
              Icon(
                rating >= star
                    ? Icons.star_rounded
                    : rating >= star - 0.5
                    ? Icons.star_half_rounded
                    : Icons.star_outline_rounded,
                size: size,
                color: Colors.amber,
              ),
          ],
        ),
      ),
    );
  }
}
