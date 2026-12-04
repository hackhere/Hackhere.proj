/// A hotel the assistant recommends in a reply.
class HotelSuggestion {
  const HotelSuggestion({
    required this.id,
    required this.name,
    required this.area,
    required this.city,
    required this.rating,
    required this.pricePerNight,
    required this.image,
  });

  final String id;
  final String name;
  final String area;
  final String city;

  /// Guest rating out of 5.
  final double rating;

  /// In Indian rupees.
  final int pricePerNight;

  /// Asset path or http(s) URL.
  final String image;

  /// Reads a HotelSuggestion from the API (API_CONTRACT.md, 7.4).
  factory HotelSuggestion.fromJson(Map<String, dynamic> json) =>
      HotelSuggestion(
        id: json['id'] as String,
        name: json['name'] as String,
        area: json['area'] as String,
        city: json['city'] as String,
        rating: (json['rating'] as num).toDouble(),
        pricePerNight: (json['pricePerNight'] as num).toInt(),
        image: json['imageUrl'] as String,
      );
}
