import 'package:latlong2/latlong.dart';

enum HotelAmenity {
  wifi('Wi-Fi'),
  pool('Pool'),
  breakfast('Breakfast'),
  spa('Spa'),
  gym('Gym'),
  parking('Parking'),
  beachAccess('Beach access');

  const HotelAmenity(this.label);
  final String label;
}

/// A hotel in search results.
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
    this.location,
    this.nearby,
  });

  final String id;
  final String name;
  final String area;
  final String city;

  /// Guest rating out of 5.
  final double rating;
  final int reviewCount;

  /// In Indian rupees, for one room.
  final int pricePerNight;
  final List<HotelAmenity> amenities;

  /// Asset path or http(s) URL.
  final String image;

  /// Where it is on the map. Null from a backend older than contract v0.5,
  /// section 6.6.
  final LatLng? location;

  /// The closest place the search was asked to be near, and how far it is.
  /// Only in results of a search with a preferred location (contract v0.5,
  /// section 6.7).
  final ({String name, double distanceKm})? nearby;

  /// Reads a Hotel from the API (API_CONTRACT.md, 7.1). Amenities the app
  /// doesn't know are skipped.
  factory Hotel.fromJson(Map<String, dynamic> json) => Hotel(
    id: json['id'] as String,
    name: json['name'] as String,
    area: json['area'] as String,
    city: json['city'] as String,
    rating: (json['rating'] as num).toDouble(),
    reviewCount: (json['reviewCount'] as num).toInt(),
    pricePerNight: (json['pricePerNight'] as num).toInt(),
    amenities: [
      for (final name in json['amenities'] as List? ?? const [])
        ?HotelAmenity.values.asNameMap()[name],
    ],
    image: json['imageUrl'] as String,
    location: switch (json['location']) {
      {'latitude': final num latitude, 'longitude': final num longitude} =>
        LatLng(latitude.toDouble(), longitude.toDouble()),
      _ => null,
    },
    nearby: switch (json['nearby']) {
      {'name': final String name, 'distanceKm': final num distanceKm} => (
        name: name,
        distanceKm: distanceKm.toDouble(),
      ),
      _ => null,
    },
  );
}
