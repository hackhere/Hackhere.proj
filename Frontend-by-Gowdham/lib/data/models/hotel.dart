enum HotelAmenity {
  wifi('Wi-Fi'),
  pool('Pool'),
  breakfast('Breakfast'),
  spa('Spa'),
  gym('Gym'),
  parking('Parking'),
  beachAccess('Beach');

  const HotelAmenity(this.label);
  final String label;
}

class Hotel {
  const Hotel({
    required this.id,
    required this.name,
    required this.area,
    required this.city,
    required this.rating,
    required this.reviewCount,
    required this.pricePerNight,
    required this.amenities,
    required this.image,
  });

  final String id;
  final String name;
  final String area;
  final String city;

  /// Guest rating out of 5.
  final double rating;
  final int reviewCount;

  /// In Indian rupees.
  final int pricePerNight;
  final List<HotelAmenity> amenities;

  /// Asset path or http(s) URL.
  final String image;
}
