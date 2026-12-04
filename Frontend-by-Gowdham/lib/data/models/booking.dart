enum BookingStatus { upcoming, completed, cancelled }

/// A stay the user has booked (API_CONTRACT.md, 6a).
class Booking {
  const Booking({
    required this.id,
    required this.reference,
    required this.hotelId,
    required this.hotelName,
    required this.area,
    required this.city,
    required this.image,
    required this.checkIn,
    required this.checkOut,
    required this.rooms,
    required this.guests,
    required this.totalPrice,
    required this.status,
  });

  final String id;

  /// Shown to the user and quoted to the hotel, such as TV-48213.
  final String reference;
  final String hotelId;
  final String hotelName;
  final String area;
  final String city;

  /// Asset path or http(s) URL.
  final String image;
  final DateTime checkIn;
  final DateTime checkOut;
  final int rooms;
  final int guests;

  /// In Indian rupees, for the whole stay.
  final int totalPrice;
  final BookingStatus status;

  int get nights => checkOut.difference(checkIn).inDays;

  factory Booking.fromJson(Map<String, dynamic> json) {
    final hotel = json['hotel'] as Map<String, dynamic>;
    return Booking(
      id: json['id'] as String,
      reference: json['reference'] as String,
      hotelId: hotel['id'] as String,
      hotelName: hotel['name'] as String,
      area: hotel['area'] as String,
      city: hotel['city'] as String,
      image: hotel['imageUrl'] as String,
      checkIn: DateTime.parse(json['checkIn'] as String),
      checkOut: DateTime.parse(json['checkOut'] as String),
      rooms: (json['rooms'] as num).toInt(),
      guests: (json['guests'] as num).toInt(),
      totalPrice: (json['totalPrice'] as num).toInt(),
      status: BookingStatus.values.byName(json['status'] as String),
    );
  }
}
