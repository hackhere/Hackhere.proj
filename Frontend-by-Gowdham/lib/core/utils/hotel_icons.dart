import 'package:material_ui/material_ui.dart';

import '../../data/models/hotel.dart';

/// Icons live here so the data models stay free of UI code.
extension HotelAmenityIcon on HotelAmenity {
  IconData get icon => switch (this) {
    HotelAmenity.wifi => Icons.wifi_rounded,
    HotelAmenity.pool => Icons.pool_rounded,
    HotelAmenity.breakfast => Icons.free_breakfast_outlined,
    HotelAmenity.spa => Icons.spa_outlined,
    HotelAmenity.gym => Icons.fitness_center_rounded,
    HotelAmenity.parking => Icons.local_parking_rounded,
    HotelAmenity.beachAccess => Icons.beach_access_rounded,
  };
}
