import 'package:material_ui/material_ui.dart';
import 'package:model_viewer_plus/model_viewer_plus.dart';
import 'package:panorama_viewer/panorama_viewer.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/widgets/app_image.dart';
import '../../../data/models/tour.dart';

/// Draws a loaded tour. Tests swap it: the real viewers need a browser or
/// the GPU.
typedef TourViewerBuilder = Widget Function(
  BuildContext context,
  HotelTour tour,
  String alt,
);

/// One tour: its poster while the file link loads, then a 3D model to turn
/// or a 360° photo to look around (contract v0.5, section 5.3). The link is
/// fetched each time the viewer opens, since real links last 15 minutes.
class TourViewer extends StatefulWidget {
  const TourViewer({
    super.key,
    required this.card,
    required this.onLoad,
    this.viewerBuilder = real,
    this.aspectRatio = 16 / 10,
  });

  final TourCard card;
  final Future<HotelTour> Function(String id) onLoad;
  final TourViewerBuilder viewerBuilder;
  final double aspectRatio;

  /// `<model-viewer>` for models (bundled, see web/index.html), and a
  /// sphere for panoramas, starting at the tour's heading.
  static Widget real(BuildContext context, HotelTour tour, String alt) =>
      switch (tour.card.kind) {
        TourKind.model => ModelViewer(
          src: tour.fileUrl,
          poster: tour.card.posterUrl,
          alt: alt,
          backgroundColor: context.colors.tint,
          cameraControls: true,
          autoRotate: true,
          ar: false,
          debugLogging: false,
        ),
        TourKind.panorama => Semantics(
          label: alt,
          image: true,
          child: PanoramaViewer(
            longitude: heading(tour.initialHeading),
            sensorControl: SensorControl.none,
            child: Image.network(tour.fileUrl),
          ),
        ),
      };

  /// Degrees from 0–360 (or beyond) to the viewer's −180 to 180.
  static double heading(double degrees) {
    final wrapped = degrees % 360;
    return wrapped > 180 ? wrapped - 360 : wrapped;
  }

  @override
  State<TourViewer> createState() => _TourViewerState();
}

class _TourViewerState extends State<TourViewer> {
  late Future<HotelTour> _tour = widget.onLoad(widget.card.id);

  @override
  void didUpdateWidget(TourViewer old) {
    super.didUpdateWidget(old);
    if (old.card.id != widget.card.id) {
      _tour = widget.onLoad(widget.card.id);
    }
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final card = widget.card;
    final alt = switch (card.kind) {
      TourKind.model => '3D model: ${card.title}',
      TourKind.panorama => '360° photo: ${card.title}',
    };
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        ClipRRect(
          borderRadius: BorderRadius.circular(20),
          child: AspectRatio(
            aspectRatio: widget.aspectRatio,
            child: Stack(
              fit: StackFit.expand,
              children: [
                FutureBuilder(
                  future: _tour,
                  builder: (context, snapshot) => switch (snapshot) {
                    AsyncSnapshot(hasData: true, :final data) =>
                      widget.viewerBuilder(context, data!, alt),
                    AsyncSnapshot(hasError: true) => _Poster(
                      card: card,
                      child: _Failed(
                        onRetry: () => setState(() {
                          _tour = widget.onLoad(card.id);
                        }),
                      ),
                    ),
                    _ => _Poster(
                      card: card,
                      child: const CircularProgressIndicator(),
                    ),
                  },
                ),
                if (card.sample)
                  const Positioned(top: 10, left: 10, child: _SampleBadge()),
              ],
            ),
          ),
        ),
        const SizedBox(height: 8),
        Text(
          card.kind == TourKind.model
              ? 'Drag to turn the model. Pinch or scroll to zoom.'
              : 'Drag to look around.',
          style: text.bodySmall?.copyWith(color: context.colors.textMuted),
        ),
      ],
    );
  }
}

class _Poster extends StatelessWidget {
  const _Poster({required this.card, required this.child});

  final TourCard card;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    return Stack(
      fit: StackFit.expand,
      children: [
        AppImage(card.posterUrl),
        ColoredBox(color: Colors.black.withValues(alpha: 0.25)),
        Center(child: child),
      ],
    );
  }
}

class _Failed extends StatelessWidget {
  const _Failed({required this.onRetry});

  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(16, 12, 8, 12),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.error_outline_rounded, color: context.colors.error),
            const SizedBox(width: 8),
            const Flexible(child: Text("We couldn't open this tour.")),
            TextButton(onPressed: onRetry, child: const Text('Try again')),
          ],
        ),
      ),
    );
  }
}

/// Demo content that doesn't show this hotel (contract v0.5, section 5.2).
class _SampleBadge extends StatelessWidget {
  const _SampleBadge();

  @override
  Widget build(BuildContext context) {
    return DecoratedBox(
      decoration: BoxDecoration(
        color: context.colors.notice,
        border: Border.all(color: context.colors.noticeLine),
        borderRadius: BorderRadius.circular(8),
      ),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
        child: Text(
          'Sample: not this hotel',
          style: Theme.of(context).textTheme.labelMedium,
        ),
      ),
    );
  }
}
