import 'hotel.dart';

enum HotelSort {
  recommended('Recommended'),
  priceLow('Price: low to high'),
  priceHigh('Price: high to low'),
  rating('Top rated');

  const HotelSort(this.label);
  final String label;
}

/// Narrows the results. Null or empty means no limit.
class HotelFilters {
  const HotelFilters({
    this.maxPrice,
    this.minRating,
    this.amenities = const {},
  });

  /// Per night, in Indian rupees.
  final int? maxPrice;
  final double? minRating;

  /// Hotels must have all of these.
  final Set<HotelAmenity> amenities;

  /// How many filters are set, for the badge on the Filters button.
  int get activeCount =>
      (maxPrice == null ? 0 : 1) +
      (minRating == null ? 0 : 1) +
      amenities.length;
}

/// Everything the search page asks the backend for.
class HotelSearchQuery {
  const HotelSearchQuery({
    required this.destination,
    required this.checkIn,
    required this.checkOut,
    required this.rooms,
    required this.guests,
    this.filters = const HotelFilters(),
    this.sort = HotelSort.recommended,
    this.near = '',
  });

  /// City, area or hotel name. Empty means anywhere.
  final String destination;
  final DateTime checkIn;
  final DateTime checkOut;
  final int rooms;
  final int guests;
  final HotelFilters filters;
  final HotelSort sort;

  /// Preferred location, such as "Baga Beach" or "airport". Empty means none.
  /// The backend puts the closest hotels first; sample data ignores it.
  final String near;

  int get nights => checkOut.difference(checkIn).inDays;
}
