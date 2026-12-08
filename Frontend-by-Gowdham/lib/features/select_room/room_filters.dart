import '../../data/models/hotel_details.dart';

enum RoomSort {
  /// The backend's order: available rooms first, then cheapest first.
  recommended('Recommended'),
  priceLow('Price: low to high'),
  priceHigh('Price: high to low');

  const RoomSort(this.label);
  final String label;
}

/// What the room page narrows the rooms by: the buttons along the top
/// ([inclusions], [freeCancellation]) and the Filters sheet (the rest).
class RoomFilters {
  const RoomFilters({
    this.inclusions = const {},
    this.freeCancellation = false,
    this.maxPrice,
    this.minGuests = 1,
    this.availableOnly = false,
    this.sort = RoomSort.recommended,
  });

  /// Rooms must include all of these.
  final Set<RoomInclusion> inclusions;
  final bool freeCancellation;

  /// Per night, in Indian rupees. Null means no limit.
  final int? maxPrice;

  /// Guests one room must sleep.
  final int minGuests;

  /// Only rooms that can be booked for the dates. Ignored without dates.
  final bool availableOnly;
  final RoomSort sort;

  /// Filters set in the sheet, for the badge on the Filters button.
  int get sheetCount =>
      (maxPrice == null ? 0 : 1) +
      (minGuests > 1 ? 1 : 0) +
      (availableOnly ? 1 : 0) +
      (sort == RoomSort.recommended ? 0 : 1);

  bool get isEmpty =>
      inclusions.isEmpty && !freeCancellation && sheetCount == 0;

  RoomFilters copyWith({
    Set<RoomInclusion>? inclusions,
    bool? freeCancellation,
    int? Function()? maxPrice,
    int? minGuests,
    bool? availableOnly,
    RoomSort? sort,
  }) => RoomFilters(
    inclusions: inclusions ?? this.inclusions,
    freeCancellation: freeCancellation ?? this.freeCancellation,
    maxPrice: maxPrice == null ? this.maxPrice : maxPrice(),
    minGuests: minGuests ?? this.minGuests,
    availableOnly: availableOnly ?? this.availableOnly,
    sort: sort ?? this.sort,
  );

  /// The rooms that pass, in the chosen order.
  List<HotelRoom> apply(List<HotelRoom> rooms) {
    final kept = [
      for (final room in rooms)
        if (room.inclusions.toSet().containsAll(inclusions) &&
            (!freeCancellation || room.refundable) &&
            (maxPrice == null || room.pricePerNight <= maxPrice!) &&
            room.maxGuests >= minGuests &&
            (!availableOnly || room.bookable))
          room,
    ];
    switch (sort) {
      case RoomSort.recommended:
        break;
      case RoomSort.priceLow:
        kept.sort((a, b) => a.pricePerNight.compareTo(b.pricePerNight));
      case RoomSort.priceHigh:
        kept.sort((a, b) => b.pricePerNight.compareTo(a.pricePerNight));
    }
    return kept;
  }
}
