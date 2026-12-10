import 'package:flutter_map/flutter_map.dart';
import 'package:material_ui/material_ui.dart';

/// The map's background and its credit, in one place so the provider can be
/// changed for the whole app.
// shortcut: OpenStreetMap's shared server has no uptime promise and isn't meant
// for heavy use; move to a paid or self-hosted tile provider before launch.
abstract final class BaseMap {
  static final _copyright = Uri.https('www.openstreetmap.org', '/copyright');

  static Widget tiles() => TileLayer(
    urlTemplate: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
    userAgentPackageName: 'com.travelverse.hotel_booking',
  );

  /// OpenStreetMap's tiles require this credit.
  static Widget credit(ValueChanged<Uri> onOpen) =>
      SimpleAttributionLayer.singleLink(
        text: '© OpenStreetMap contributors',
        onTap: () => onOpen(_copyright),
      );
}
