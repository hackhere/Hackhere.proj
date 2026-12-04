import '../../core/api/api_client.dart';
import '../mock_data/sample_bookings.dart';
import '../models/booking.dart';

/// The logged-in user's bookings. Without a backend ([api] null) it returns
/// sample bookings.
class BookingRepository {
  const BookingRepository(this.api);

  final ApiClient? api;

  Future<List<Booking>> list() async {
    final api = this.api;
    if (api == null) return SampleBookings.all();
    final json = await api.get('/v1/bookings');
    return readJson(
      () => [
        for (final booking in json['bookings'] as List)
          Booking.fromJson(booking as Map<String, dynamic>),
      ],
    );
  }
}
