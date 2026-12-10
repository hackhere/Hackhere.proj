import 'package:flutter_map/flutter_map.dart';
import 'package:material_ui/material_ui.dart';

import '../../../app/theme.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/widgets/app_image.dart';
import '../../../core/widgets/base_map.dart';
import '../../../core/widgets/status_message.dart';
import '../../../data/models/hotel.dart';

/// The search results on a map, each as a pin with its price. Tapping a pin
/// shows the hotel's card, which opens the hotel. Pins that would overlap
/// become one, such as "3 stays", which zooms in to them.
///
/// Fingers move it: drag, pinch, double tap, or double tap and slide to zoom
/// with one finger. On a computer, drag and scroll.
class HotelMapScreen extends StatefulWidget {
  const HotelMapScreen({
    super.key,
    required this.hotels,
    required this.destination,
    required this.onViewHotel,
    required this.onOpenLink,
    this.showTiles = true,
  });

  final List<Hotel> hotels;

  /// What was searched for. Empty means anywhere.
  final String destination;
  final ValueChanged<Hotel> onViewHotel;

  /// Opens the map credit's web page.
  final ValueChanged<Uri> onOpenLink;

  /// False in tests, which can't download map tiles.
  final bool showTiles;

  @override
  State<HotelMapScreen> createState() => _HotelMapScreenState();
}

class _HotelMapScreenState extends State<HotelMapScreen> {
  static const _minZoom = 3.0;
  static const _maxZoom = 18.0;
  static const _pinSize = Size(84, 48);

  final _map = MapController();
  late final _hotels = [
    for (final hotel in widget.hotels)
      if (hotel.location != null) hotel,
  ];
  Hotel? _selected;

  @override
  void dispose() {
    _map.dispose();
    super.dispose();
  }

  CameraFit _fit(List<Hotel> hotels, {required double maxZoom}) =>
      CameraFit.coordinates(
        coordinates: [for (final hotel in hotels) hotel.location!],
        // Keeps the pins clear of the edges and the card.
        padding: const EdgeInsets.fromLTRB(56, 56, 56, 190),
        maxZoom: maxZoom,
      );

  /// The hotels, with those whose pins would overlap the first one's together.
  List<List<Hotel>> _groups(MapCamera camera) {
    // shortcut: hotels at the very same spot stay stacked when fully zoomed in;
    // list them in the card if two hotels ever share an address.
    if (camera.zoom >= _maxZoom) {
      return [
        for (final hotel in _hotels) [hotel],
      ];
    }
    final groups = <List<Hotel>>[];
    for (final hotel in _hotels) {
      final spot = camera.projectAtZoom(hotel.location!);
      final near = groups.where((group) {
        final gap = camera.projectAtZoom(group.first.location!) - spot;
        return gap.dx.abs() < _pinSize.width && gap.dy.abs() < _pinSize.height;
      }).firstOrNull;
      near == null ? groups.add([hotel]) : near.add(hotel);
    }
    return groups;
  }

  Marker _pin(List<Hotel> group) {
    final hotel = group.first;
    final price = Formatters.inr(hotel.pricePerNight);
    final count = Formatters.count(group.length, 'stay');
    final single = group.length == 1;
    return Marker(
      key: ValueKey(hotel.id),
      point: hotel.location!,
      width: _pinSize.width,
      height: _pinSize.height,
      child: _Pin(
        text: single ? price : count,
        label: single
            ? '${hotel.name}, $price a night'
            : '$count near ${hotel.area}, ${hotel.city}. Zoom in',
        selected: group.contains(_selected),
        onTap: () {
          setState(() => _selected = single ? hotel : null);
          if (!single) _map.fitCamera(_fit(group, maxZoom: _maxZoom));
        },
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final selected = _selected;
    final place = widget.destination.isEmpty
        ? 'all destinations'
        : widget.destination;
    return Scaffold(
      backgroundColor: context.colors.mist,
      appBar: AppBar(
        backgroundColor: context.colors.surface,
        surfaceTintColor: Colors.transparent,
        title: Text(
          '${Formatters.count(_hotels.length, 'stay')} in $place',
          style: Theme.of(context).textTheme.titleMedium,
        ),
      ),
      body: _hotels.isEmpty
          ? const Center(
              child: SingleChildScrollView(
                child: StatusMessage(
                  icon: Icons.location_off_outlined,
                  title: "These stays can't be shown on a map",
                  body: 'Go back to see them as a list.',
                ),
              ),
            )
          : SafeArea(
              child: Stack(
                children: [
                  FlutterMap(
                    mapController: _map,
                    options: MapOptions(
                      initialCameraFit: _fit(_hotels, maxZoom: 15),
                      minZoom: _minZoom,
                      maxZoom: _maxZoom,
                      backgroundColor: context.colors.tint,
                      interactionOptions: const InteractionOptions(
                        flags: InteractiveFlag.all & ~InteractiveFlag.rotate,
                      ),
                      onTap: (_, _) => setState(() => _selected = null),
                    ),
                    children: [
                      if (widget.showTiles) BaseMap.tiles(),
                      Builder(
                        builder: (context) => MarkerLayer(
                          markers: [
                            for (final group in _groups(MapCamera.of(context)))
                              _pin(group),
                          ],
                        ),
                      ),
                      BaseMap.credit(widget.onOpenLink),
                    ],
                  ),
                  if (selected != null)
                    Positioned(
                      left: 16,
                      right: 16,
                      // Above the map's credit, which has to stay visible.
                      bottom: 36,
                      child: Center(
                        child: ConstrainedBox(
                          constraints: const BoxConstraints(maxWidth: 440),
                          child: _HotelCard(
                            hotel: selected,
                            onTap: () => widget.onViewHotel(selected),
                          ),
                        ),
                      ),
                    ),
                ],
              ),
            ),
    );
  }
}

class _Pin extends StatelessWidget {
  const _Pin({
    required this.text,
    required this.label,
    required this.selected,
    required this.onTap,
  });

  final String text;

  /// For screen readers.
  final String label;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final colors = context.colors;
    return Semantics(
      button: true,
      selected: selected,
      label: label,
      excludeSemantics: true,
      onTap: onTap,
      child: GestureDetector(
        behavior: HitTestBehavior.opaque,
        onTap: onTap,
        child: Center(
          child: Material(
            color: selected ? colors.primaryFill : colors.surface,
            elevation: 3,
            shape: StadiumBorder(
              side: BorderSide(color: selected ? Colors.white : colors.primary),
            ),
            clipBehavior: Clip.antiAlias,
            child: InkWell(
              onTap: onTap,
              child: Padding(
                padding: const EdgeInsets.symmetric(
                  horizontal: 10,
                  vertical: 6,
                ),
                // Shrinks long prices and large text to the pin's width.
                child: FittedBox(
                  fit: BoxFit.scaleDown,
                  child: Text(
                    text,
                    style: Theme.of(context).textTheme.labelMedium
                        ?.copyWith(color: selected ? Colors.white : colors.ink),
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _HotelCard extends StatelessWidget {
  const _HotelCard({required this.hotel, required this.onTap});

  final Hotel hotel;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final muted = text.bodySmall?.copyWith(color: context.colors.textMuted);
    return Material(
      color: context.colors.surface,
      elevation: 6,
      borderRadius: BorderRadius.circular(AppTheme.radiusLarge),
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onTap,
        child: IntrinsicHeight(
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              // Stack keeps the photo's own size out of the card's height.
              SizedBox(
                width: 110,
                child: Stack(
                  children: [Positioned.fill(child: AppImage(hotel.image))],
                ),
              ),
              Expanded(
                child: Padding(
                  padding: const EdgeInsets.all(14),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        hotel.name,
                        style: text.titleMedium,
                        maxLines: 2,
                        overflow: TextOverflow.ellipsis,
                      ),
                      const SizedBox(height: 2),
                      Text(
                        '${hotel.area}, ${hotel.city}',
                        style: muted,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                      ),
                      const SizedBox(height: 8),
                      Wrap(
                        spacing: 10,
                        crossAxisAlignment: WrapCrossAlignment.center,
                        children: [
                          Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              Icon(
                                Icons.star_rounded,
                                size: 16,
                                color: context.colors.accent,
                              ),
                              const SizedBox(width: 3),
                              Text('${hotel.rating}', style: text.labelMedium),
                            ],
                          ),
                          Text.rich(
                            TextSpan(
                              children: [
                                TextSpan(
                                  text: Formatters.inr(hotel.pricePerNight),
                                  style: text.labelLarge,
                                ),
                                TextSpan(text: ' /night', style: muted),
                              ],
                            ),
                          ),
                        ],
                      ),
                    ],
                  ),
                ),
              ),
              Icon(
                Icons.chevron_right_rounded,
                color: context.colors.textMuted,
              ),
              const SizedBox(width: 8),
            ],
          ),
        ),
      ),
    );
  }
}
