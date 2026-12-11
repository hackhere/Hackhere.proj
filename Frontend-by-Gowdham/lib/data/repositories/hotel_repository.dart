import '../../core/api/api_client.dart';
import '../../core/api/api_exception.dart';
import '../mock_data/sample_hotel_details.dart';
import '../mock_data/sample_hotels.dart';
import '../models/chat_message.dart';
import '../models/hotel.dart';
import '../models/hotel_details.dart';
import '../models/room_layout.dart';
import '../models/tour.dart';
import '../models/hotel_search_query.dart';

/// Hotel search and the hotel details page. Without a backend ([api] null) it
/// uses the sample hotels.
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
        if (query.near.isNotEmpty) 'near': query.near,
      },
    );
    return readJson(
      () => [
        for (final hotel in json['hotels'] as List)
          Hotel.fromJson(hotel as Map<String, dynamic>),
      ],
    );
  }

  /// The details page. With [query], prices and availability are for its
  /// dates, rooms and guests; without, the usual prices.
  Future<HotelDetails> details(String id, {HotelSearchQuery? query}) async {
    final api = this.api;
    if (api == null) return SampleHotelDetails.details(id);
    final json = await api.get(
      '/v1/hotels/${Uri.encodeComponent(id)}',
      query: query == null
          ? const {}
          : {
              'checkIn': _date(query.checkIn),
              'checkOut': _date(query.checkOut),
              'rooms': '${query.rooms}',
              'guests': '${query.guests}',
            },
    );
    return readJson(
      () => HotelDetails.fromJson(json['hotel'] as Map<String, dynamic>),
    );
  }

  /// The floors and room numbers of one room type, for picking a room.
  Future<RoomLayout> layout(
    String hotelId,
    String roomId, {
    HotelSearchQuery? query,
  }) async {
    final api = this.api;
    if (api == null) return SampleHotelDetails.layout(hotelId, roomId);
    final json = await _optional(
      () => api.get(
        '/v1/hotels/${Uri.encodeComponent(hotelId)}'
        '/rooms/${Uri.encodeComponent(roomId)}/layout',
        query: query == null
            ? const {}
            : {
                'checkIn': _date(query.checkIn),
                'checkOut': _date(query.checkOut),
                'rooms': '${query.rooms}',
                'guests': '${query.guests}',
              },
      ),
    );
    return readJson(
      () => RoomLayout.fromJson(json['layout'] as Map<String, dynamic>),
    );
  }

  /// The hotel's 360° photos and 3D models, without their files (contract
  /// v0.5, section 5.2). Kinds this app doesn't know are skipped.
  Future<List<TourCard>> tours(String hotelId) async {
    final api = this.api;
    if (api == null) return const [];
    final json = await api.get(
      '/v1/hotels/${Uri.encodeComponent(hotelId)}/tours',
    );
    return readJson(
      () => [
        for (final tour in json['tours'] as List)
          ?TourCard.fromJson(tour as Map<String, dynamic>),
      ],
    );
  }

  /// One tour with its file, for when its viewer opens (section 5.3). Don't
  /// keep the result: real file links last 15 minutes.
  Future<HotelTour> tour(String id) async {
    final api = this.api;
    if (api == null) throw const ApiException('not_found', status: 404);
    final json = await api.get('/v1/tours/${Uri.encodeComponent(id)}');
    return readJson(
      () => HotelTour.fromJson(json['tour'] as Map<String, dynamic>),
    );
  }

  /// Not in contract v0.5: throws [ApiException.notSupported] when the
  /// backend doesn't offer reviews.
  Future<HotelReviews> reviews(String id) async {
    final api = this.api;
    if (api == null) return SampleHotelDetails.reviews(id);
    final json = await _optional(
      () => api.get('/v1/hotels/${Uri.encodeComponent(id)}/reviews'),
    );
    return readJson(() => HotelReviews.fromJson(json));
  }

  /// Whether the backend answers questions about one hotel ([ask]). Not in
  /// contract v0.5, so pages check before showing the assistant. A `GET` on
  /// the `POST`-only path answers `405` when it exists and `404` when not.
  Future<bool> supportsAsk(String id) async {
    final api = this.api;
    if (api == null) return true;
    try {
      await api.get('/v1/hotels/${Uri.encodeComponent(id)}/ask');
      return true;
    } on ApiException catch (error) {
      if (error.status == 404) return false;
      if (error.status == 405) return true;
      rethrow;
    }
  }

  /// Answers the last question in [conversation], about this hotel only.
  /// Not in contract v0.5: see [supportsAsk].
  Future<ChatMessage> ask(String id, List<ChatMessage> conversation) async {
    final api = this.api;
    if (api == null) return SampleHotelDetails.answer(id);
    final json = await _optional(
      () => api.post('/v1/hotels/${Uri.encodeComponent(id)}/ask', {
        'messages': [
          for (final message in conversation)
            {'role': message.role.name, 'text': message.text},
        ],
      }),
    );
    return readJson(
      () => ChatMessage.fromJson(json['reply'] as Map<String, dynamic>),
    );
  }

  /// For endpoints that aren't in the contract yet. They're only called for
  /// a hotel or room the details page has just loaded, so a `404` means the
  /// backend doesn't have the endpoint, not that the hotel is gone.
  static Future<Map<String, dynamic>> _optional(
    Future<Map<String, dynamic>> Function() call,
  ) async {
    try {
      return await call();
    } on ApiException catch (error) {
      if (error.status == 404 || error.status == 405) {
        throw ApiException(
          ApiException.notSupported,
          status: error.status,
          requestId: error.requestId,
        );
      }
      rethrow;
    }
  }

  static String _date(DateTime date) =>
      '${date.year}-${_two(date.month)}-${_two(date.day)}';
  static String _two(int n) => n.toString().padLeft(2, '0');
}
