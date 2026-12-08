import 'package:flutter_map/flutter_map.dart';
import 'package:latlong2/latlong.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/constants/app_colors.dart';

/// The address, a map with the hotel marked, and a button that opens a maps
/// app for directions.
class LocationSection extends StatelessWidget {
  const LocationSection({
    super.key,
    required this.address,
    required this.latitude,
    required this.longitude,
    required this.onOpenMaps,
    this.showTiles = true,
  });

  final String address;
  final double latitude;
  final double longitude;
  final ValueChanged<Uri> onOpenMaps;

  /// False in tests, which can't download map tiles.
  final bool showTiles;

  static final _osmCopyright = Uri.https('www.openstreetmap.org', '/copyright');

  /// Opens in Google Maps, or the phone's maps app, with no API key.
  Uri get directionsUri => Uri.https('www.google.com', '/maps/search/', {
    'api': '1',
    'query': '$latitude,$longitude',
  });

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final point = LatLng(latitude, longitude);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Icon(Icons.place_outlined, color: context.colors.primary),
            const SizedBox(width: 8),
            Expanded(child: Text(address, style: text.bodyLarge)),
          ],
        ),
        const SizedBox(height: 12),
        ClipRRect(
          borderRadius: BorderRadius.circular(20),
          child: SizedBox(
            height: 280,
            child: Semantics(
              label: 'Map showing the hotel at $address',
              child: showTiles
                  ? FlutterMap(
                      options: MapOptions(
                        initialCenter: point,
                        initialZoom: 15,
                        // No scroll-wheel zoom, so scrolling the page past the
                        // map doesn't zoom it.
                        interactionOptions: const InteractionOptions(
                          flags:
                              InteractiveFlag.drag |
                              InteractiveFlag.pinchZoom |
                              InteractiveFlag.doubleTapZoom,
                        ),
                      ),
                      children: [
                        TileLayer(
                          urlTemplate:
                              'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
                          userAgentPackageName: 'com.travelverse.hotel_booking',
                        ),
                        MarkerLayer(
                          markers: [
                            Marker(
                              point: point,
                              width: 44,
                              height: 44,
                              alignment: Alignment.topCenter,
                              child: Icon(
                                Icons.location_on_rounded,
                                size: 44,
                                color: context.colors.primary,
                              ),
                            ),
                          ],
                        ),
                        // OpenStreetMap's tiles require this credit.
                        SimpleAttributionLayer.singleLink(
                          text: '© OpenStreetMap contributors',
                          onTap: () => onOpenMaps(_osmCopyright),
                        ),
                      ],
                    )
                  : ColoredBox(color: context.colors.tint),
            ),
          ),
        ),
        const SizedBox(height: 12),
        OutlinedButton.icon(
          onPressed: () => onOpenMaps(directionsUri),
          icon: const Icon(Icons.directions_outlined, size: 18),
          label: const Text('Open in Maps'),
        ),
      ],
    );
  }
}
