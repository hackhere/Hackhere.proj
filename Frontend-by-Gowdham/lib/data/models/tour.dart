/// A 360° photo or a 3D model (contract v0.5, section 5).
enum TourKind {
  /// An equirectangular photo (2:1) to look around in.
  panorama,

  /// A binary glTF (`.glb`) model to turn and zoom.
  model;

  static TourKind? parse(String? value) => switch (value) {
    'panorama' => panorama,
    'model' => model,
    _ => null,
  };
}

/// A tour as `GET /v1/hotels/{id}/tours` lists it, without its file.
class TourCard {
  const TourCard({
    required this.id,
    required this.kind,
    required this.title,
    required this.posterUrl,
    this.roomId,
    this.sample = false,
  });

  final String id;
  final TourKind kind;
  final String title;
  final String posterUrl;

  /// The room type it shows. Null when it shows the hotel itself.
  final String? roomId;

  /// Demo content that doesn't show this hotel: label it "Sample".
  final bool sample;

  /// Null for a kind this app doesn't know, which the list skips.
  static TourCard? fromJson(Map<String, dynamic> json) {
    final kind = TourKind.parse(json['kind'] as String?);
    if (kind == null) return null;
    return TourCard(
      id: json['id'] as String,
      kind: kind,
      title: json['title'] as String,
      posterUrl: json['posterUrl'] as String,
      roomId: json['roomId'] as String?,
      sample: json['sample'] as bool? ?? false,
    );
  }
}

/// One tour with its file, from `GET /v1/tours/{id}`. Fetch it when the
/// viewer opens and don't keep it: real file links last 15 minutes.
class HotelTour {
  const HotelTour({
    required this.card,
    required this.fileUrl,
    this.initialHeading = 0,
    this.expiresAt,
  });

  final TourCard card;
  final String fileUrl;

  /// Degrees: the direction a panorama starts facing.
  final double initialHeading;

  /// When [fileUrl] stops working. Null for links that don't expire.
  final DateTime? expiresAt;

  factory HotelTour.fromJson(Map<String, dynamic> json) {
    final file = json['file'] as Map<String, dynamic>;
    final viewer = json['viewer'] as Map<String, dynamic>?;
    final expires = file['expiresAt'] as String?;
    return HotelTour(
      card:
          TourCard.fromJson(json) ??
          (throw FormatException('Unknown tour kind: ${json['kind']}')),
      fileUrl: file['url'] as String,
      initialHeading: (viewer?['initialHeading'] as num?)?.toDouble() ?? 0,
      expiresAt: expires == null ? null : DateTime.parse(expires),
    );
  }
}

extension TourLists on List<TourCard> {
  /// The first tour of [kind] for [roomId] (null: the hotel itself).
  TourCard? find(TourKind kind, {String? roomId}) {
    for (final tour in this) {
      if (tour.kind == kind && tour.roomId == roomId) return tour;
    }
    return null;
  }
}
