import '../../core/api/api_client.dart';
import '../mock_data/sample_hotels.dart';
import '../models/hotel.dart';
import '../models/hotel_search_query.dart';

/// Hotel search. Without a backend ([api] null) it searches the sample hotels.
class HotelRepository {
  const HotelRepository(this.api);

  final ApiClient? api;

  Future<List<Hotel>> search(HotelSearchQuery query) async {
    final api = this.api;
    if (api == null) return SampleHotels.search(query);
    final filters = query.filters;
    final json = await api.get(
      '/v1/hotels/search',
      query: {
        if (query.destination.isNotEmpty) 'destination': query.destination,
        'checkIn': _date(query.checkIn),
        'checkOut': _date(query.checkOut),
        'rooms': '${query.rooms}',
        'guests': '${query.guests}',
        if (filters.maxPrice != null) 'maxPrice': '${filters.maxPrice}',
        if (filters.minRating != null) 'minRating': '${filters.minRating}',
        if (filters.amenities.isNotEmpty)
          'amenities': filters.amenities.map((a) => a.name).join(','),
        'sort': query.sort.name,
      },
    );
    return readJson(
      () => [
        for (final hotel in json['hotels'] as List)
          Hotel.fromJson(hotel as Map<String, dynamic>),
      ],
    );
  }

  static String _date(DateTime date) =>
      '${date.year}-${_two(date.month)}-${_two(date.day)}';
  static String _two(int n) => n.toString().padLeft(2, '0');
}
