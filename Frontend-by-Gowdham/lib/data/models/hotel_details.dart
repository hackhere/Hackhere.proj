import 'hotel.dart';

/// Whether a room can be booked for the dates asked for. Only known when
/// dates were sent (API contract v0.4, section 1.3).
enum RoomAvailability {
  available,
  soldOut,
  tooSmall,

  /// A value this version of the app doesn't know: the room can't be booked.
  unknown,
}

/// What a room's price includes at no extra cost. Values the app doesn't
/// know are skipped.
enum RoomInclusion {
  breakfast('Breakfast included'),
  wifi('Free Wi-Fi'),
  parking('Free parking'),
  airportPickup('Airport pickup'),
  lateCheckout('Late check-out'),
  minibar('Free minibar');

  const RoomInclusion(this.label);
  final String label;
}

class HotelPhoto {
  const HotelPhoto({required this.image, this.caption});

  /// Asset path or http(s) URL.
  final String image;
  final String? caption;

  factory HotelPhoto.fromJson(Map<String, dynamic> json) => HotelPhoto(
    image: json['imageUrl'] as String,
    caption: json['caption'] as String?,
  );
}

class HotelRoom {
  const HotelRoom({
    required this.id,
    required this.name,
    required this.maxGuests,
    required this.beds,
    required this.pricePerNight,
    required this.refundable,
    this.description,
    this.photos = const [],
    this.availability,
    this.cancellationPolicy,
    this.inclusions = const [],
  });

  final String id;
  final String name;
  final String? description;
  final int maxGuests;

  /// Ready to show, such as "1 king bed".
  final String beds;
  final List<HotelPhoto> photos;

  /// In Indian rupees for one room: averaged over the stay with dates, the
  /// usual price without.
  final int pricePerNight;

  /// Null when the page was opened without dates.
  final RoomAvailability? availability;
  final bool refundable;
  final String? cancellationPolicy;

  /// What the price includes at no extra cost. Not in contract v0.5: empty
  /// until the backend sends it, and the room page then hides its buttons.
  final List<RoomInclusion> inclusions;

  /// Can be booked for the dates asked for, or no dates were given.
  bool get bookable =>
      availability == null || availability == RoomAvailability.available;

  factory HotelRoom.fromJson(Map<String, dynamic> json) {
    final availability = json['availability'] as String?;
    return HotelRoom(
      id: json['id'] as String,
      name: json['name'] as String,
      description: json['description'] as String?,
      maxGuests: (json['maxGuests'] as num).toInt(),
      beds: json['beds'] as String,
      photos: [
        for (final photo in json['photos'] as List? ?? const [])
          HotelPhoto.fromJson(photo as Map<String, dynamic>),
      ],
      pricePerNight: (json['pricePerNight'] as num).toInt(),
      availability: availability == null
          ? null
          : RoomAvailability.values.asNameMap()[availability] ??
                RoomAvailability.unknown,
      refundable: json['refundable'] as bool,
      cancellationPolicy: json['cancellationPolicy'] as String?,
      inclusions: [
        for (final name in json['inclusions'] as List? ?? const [])
          ?RoomInclusion.values.asNameMap()[name],
      ],
    );
  }
}

/// The hotel details page (API contract v0.4, section 1; v0.5, section 5.1).
class HotelDetails {
  const HotelDetails({
    required this.hotel,
    required this.address,
    required this.latitude,
    required this.longitude,
    required this.description,
    required this.photos,
    required this.checkInTime,
    required this.checkOutTime,
    required this.policies,
    required this.rooms,
    this.has360 = false,
    this.has3d = false,
  });

  /// The same fields as a search result, so the wishlist can save it.
  final Hotel hotel;
  final String address;
  final double latitude;
  final double longitude;

  /// Plain text; `\n` separates paragraphs.
  final String description;

  /// At least one; the first is the cover.
  final List<HotelPhoto> photos;

  /// `HH:MM`, 24-hour, hotel local time.
  final String checkInTime;
  final String checkOutTime;
  final List<String> policies;

  /// Available rooms first, then cheapest first.
  final List<HotelRoom> rooms;

  /// Whether `GET /v1/hotels/{id}/tours` has a 360° photo or a 3D model
  /// (contract v0.5, section 5.1). Show those buttons only when true.
  final bool has360;
  final bool has3d;

  factory HotelDetails.fromJson(Map<String, dynamic> json) {
    final location = json['location'] as Map<String, dynamic>;
    final photos = [
      for (final photo in json['photos'] as List? ?? const [])
        HotelPhoto.fromJson(photo as Map<String, dynamic>),
    ];
    final hotel = Hotel.fromJson(json);
    return HotelDetails(
      hotel: hotel,
      address: json['address'] as String,
      latitude: (location['latitude'] as num).toDouble(),
      longitude: (location['longitude'] as num).toDouble(),
      description: json['description'] as String,
      // The contract promises at least one photo; fall back to the cover.
      photos: photos.isEmpty ? [HotelPhoto(image: hotel.image)] : photos,
      checkInTime: json['checkInTime'] as String,
      checkOutTime: json['checkOutTime'] as String,
      policies: [for (final rule in json['policies'] as List) rule as String],
      rooms: [
        for (final room in json['rooms'] as List)
          HotelRoom.fromJson(room as Map<String, dynamic>),
      ],
      has360: json['has360'] as bool? ?? false,
      has3d: json['has3d'] as bool? ?? false,
    );
  }
}

/// A guest's written review.
class HotelReview {
  const HotelReview({
    required this.id,
    required this.authorName,
    required this.rating,
    required this.text,
    required this.stayedIn,
  });

  final String id;
  final String authorName;

  /// 1 to 5.
  final int rating;
  final String text;

  /// The month of the stay.
  final DateTime stayedIn;

  factory HotelReview.fromJson(Map<String, dynamic> json) => HotelReview(
    id: json['id'] as String,
    authorName: json['authorName'] as String,
    rating: (json['rating'] as num).toInt(),
    text: json['text'] as String,
    stayedIn: DateTime.parse('${json['stayedIn']}-01'),
  );
}

/// The rating summary and the newest written reviews. [reviews] can be empty
/// while [reviewCount] isn't: ratings without written reviews.
class HotelReviews {
  const HotelReviews({
    required this.rating,
    required this.reviewCount,
    required this.reviews,
  });

  final double rating;
  final int reviewCount;
  final List<HotelReview> reviews;

  factory HotelReviews.fromJson(Map<String, dynamic> json) => HotelReviews(
    rating: (json['rating'] as num).toDouble(),
    reviewCount: (json['reviewCount'] as num).toInt(),
    reviews: [
      for (final review in json['reviews'] as List)
        HotelReview.fromJson(review as Map<String, dynamic>),
    ],
  );
}
