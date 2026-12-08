import 'package:material_ui/material_ui.dart';

import '../../../core/widgets/app_image.dart';
import '../../../data/models/hotel_details.dart';

/// The hotel's photos, one at a time: swipe, or use the arrows.
class PhotoGallery extends StatefulWidget {
  const PhotoGallery({
    super.key,
    required this.photos,
    required this.hotelName,
    this.height = 320,
  });

  final List<HotelPhoto> photos;
  final String hotelName;
  final double height;

  @override
  State<PhotoGallery> createState() => _PhotoGalleryState();
}

class _PhotoGalleryState extends State<PhotoGallery> {
  final _pages = PageController();
  int _index = 0;

  @override
  void dispose() {
    _pages.dispose();
    super.dispose();
  }

  void _go(int index) => _pages.animateToPage(
    index,
    duration: const Duration(milliseconds: 300),
    curve: Curves.easeOutCubic,
  );

  @override
  Widget build(BuildContext context) {
    final photos = widget.photos;
    final caption = photos[_index].caption;
    return ClipRRect(
      borderRadius: BorderRadius.circular(20),
      child: SizedBox(
        height: widget.height,
        child: Stack(
          fit: StackFit.expand,
          children: [
            PageView.builder(
              controller: _pages,
              itemCount: photos.length,
              onPageChanged: (index) => setState(() => _index = index),
              itemBuilder: (_, index) => AppImage(
                photos[index].image,
                semanticLabel:
                    photos[index].caption ??
                    'Photo ${index + 1} of ${widget.hotelName}',
              ),
            ),
            if (caption != null || photos.length > 1)
              Positioned(
                left: 12,
                bottom: 12,
                child: _Badge(
                  [
                    if (photos.length > 1) '${_index + 1} / ${photos.length}',
                    ?caption,
                  ].join(' · '),
                ),
              ),
            if (photos.length > 1) ...[
              if (_index > 0)
                _Arrow(
                  alignment: Alignment.centerLeft,
                  icon: Icons.chevron_left_rounded,
                  tooltip: 'Previous photo',
                  onPressed: () => _go(_index - 1),
                ),
              if (_index < photos.length - 1)
                _Arrow(
                  alignment: Alignment.centerRight,
                  icon: Icons.chevron_right_rounded,
                  tooltip: 'Next photo',
                  onPressed: () => _go(_index + 1),
                ),
            ],
          ],
        ),
      ),
    );
  }
}

class _Badge extends StatelessWidget {
  const _Badge(this.label);

  final String label;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      decoration: BoxDecoration(
        color: Colors.black.withValues(alpha: 0.55),
        borderRadius: BorderRadius.circular(999),
      ),
      child: Text(
        label,
        style: Theme.of(context).textTheme.labelMedium
            ?.copyWith(color: Colors.white),
      ),
    );
  }
}

class _Arrow extends StatelessWidget {
  const _Arrow({
    required this.alignment,
    required this.icon,
    required this.tooltip,
    required this.onPressed,
  });

  final Alignment alignment;
  final IconData icon;
  final String tooltip;
  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) {
    return Align(
      alignment: alignment,
      child: Padding(
        padding: const EdgeInsets.all(8),
        child: IconButton.filled(
          tooltip: tooltip,
          onPressed: onPressed,
          style: IconButton.styleFrom(
            backgroundColor: Colors.white.withValues(alpha: 0.9),
            foregroundColor: Colors.black87,
          ),
          icon: Icon(icon),
        ),
      ),
    );
  }
}
