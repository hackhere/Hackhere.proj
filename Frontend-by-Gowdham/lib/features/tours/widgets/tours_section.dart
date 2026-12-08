import 'package:material_ui/material_ui.dart';

import '../../../data/models/tour.dart';
import 'tour_viewer.dart';

/// A hotel's 360° photos and 3D models: one viewer, and a choice of tour
/// below it when there is more than one.
class ToursSection extends StatefulWidget {
  const ToursSection({
    super.key,
    required this.tours,
    required this.onLoadTour,
    this.viewerBuilder = TourViewer.real,
  });

  /// At least one.
  final List<TourCard> tours;
  final Future<HotelTour> Function(String id) onLoadTour;
  final TourViewerBuilder viewerBuilder;

  @override
  State<ToursSection> createState() => _ToursSectionState();
}

class _ToursSectionState extends State<ToursSection> {
  int _index = 0;

  @override
  Widget build(BuildContext context) {
    final tours = widget.tours;
    final index = _index.clamp(0, tours.length - 1);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        TourViewer(
          card: tours[index],
          onLoad: widget.onLoadTour,
          viewerBuilder: widget.viewerBuilder,
        ),
        if (tours.length > 1) ...[
          const SizedBox(height: 12),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              for (final (i, tour) in tours.indexed)
                ChoiceChip(
                  avatar: Icon(
                    tour.kind == TourKind.model
                        ? Icons.view_in_ar_rounded
                        : Icons.threesixty_rounded,
                    size: 18,
                  ),
                  label: Text(
                    tour.sample ? '${tour.title} (sample)' : tour.title,
                  ),
                  selected: i == index,
                  onSelected: (_) => setState(() => _index = i),
                ),
            ],
          ),
        ],
      ],
    );
  }
}
