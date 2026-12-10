import 'dart:math';

import '../../core/api/api_client.dart';
import '../../core/api/api_exception.dart';
import '../models/booking_request.dart';
import '../models/checkout.dart';

/// Quoting, booking, cancelling and reviewing stays (contract v0.5, sections
/// 1, 3 and 9.3). Every call needs the backend and a logged-in user; without
/// a backend ([api] null) they fail with [ApiException.notConnected].
///
/// Payment isn't built yet. [confirmWithoutPaying] stands in for it: it uses
/// the backend's mock provider (section 2.3), which moves no money.
class CheckoutRepository {
  const CheckoutRepository(this.api);

  final ApiClient? api;

  ApiClient get _api =>
      api ?? (throw const ApiException(ApiException.notConnected));

  static String _date(DateTime day) =>
      '${day.year.toString().padLeft(4, '0')}-'
      '${day.month.toString().padLeft(2, '0')}-'
      '${day.day.toString().padLeft(2, '0')}';

  static String _path(String bookingId) =>
      '/v1/bookings/${Uri.encodeComponent(bookingId)}';

  /// A new random value for each tap on Book; resent unchanged on a retry.
  static String newIdempotencyKey() {
    final random = Random.secure();
    return [
      for (var i = 0; i < 16; i++)
        random.nextInt(256).toRadixString(16).padLeft(2, '0'),
    ].join();
  }

  Future<Quote> quote(BookingRequest request, {String? offerCode}) async {
    final code = offerCode?.trim() ?? '';
    final json = await _api.post('/v1/quotes', {
      'hotelId': request.hotelId,
      'roomId': request.roomId,
      'checkIn': _date(request.checkIn),
      'checkOut': _date(request.checkOut),
      'rooms': request.rooms,
      'guests': request.guests,
      if (code.isNotEmpty) 'offerCode': code,
      // The server takes a picked room only when booking one room.
      if (request.roomNumber != null && request.rooms == 1)
        'roomNumber': request.roomNumber,
    });
    return readJson(
      () => Quote.fromJson(json['quote'] as Map<String, dynamic>),
    );
  }

  /// Books the quote and holds the room until `payBy`.
  Future<BookedStay> book(String quoteId, String idempotencyKey) async {
    final json = await _api.post(
      '/v1/bookings',
      {'quoteId': quoteId},
      {'Idempotency-Key': idempotencyKey},
    );
    return readJson(
      () => BookedStay.fromJson(json['booking'] as Map<String, dynamic>),
    );
  }

  /// The payment placeholder: confirms the booking through the mock
  /// provider. Fails with `payments_unavailable` when the server uses a real
  /// provider, since real payment isn't built in the app yet.
  Future<BookedStay> confirmWithoutPaying(String bookingId) async {
    final api = _api;
    final started = await api.post('${_path(bookingId)}/payment');
    final payment = readJson(() => started['payment'] as Map<String, dynamic>);
    if (payment['provider'] != 'mock') {
      throw const ApiException('payments_unavailable');
    }
    final orderId = Uri.encodeComponent(payment['orderId'] as String);
    final paid = await api.post('/v1/dev/payments/$orderId/pay');
    final json = await api.post('${_path(bookingId)}/payment/verify', paid);
    return readJson(
      () => BookedStay.fromJson(json['booking'] as Map<String, dynamic>),
    );
  }

  Future<CancellationPreview> cancellation(String bookingId) async {
    final json = await _api.get('${_path(bookingId)}/cancellation');
    return readJson(
      () => CancellationPreview.fromJson(
        json['cancellation'] as Map<String, dynamic>,
      ),
    );
  }

  Future<void> cancel(String bookingId) =>
      _api.post('${_path(bookingId)}/cancel');

  /// The guest's review of this stay, or null if not written yet.
  Future<MyReview?> myReview(String bookingId) async {
    try {
      final json = await _api.get('${_path(bookingId)}/review');
      return readJson<MyReview>(
        () => MyReview.fromJson(json['review'] as Map<String, dynamic>),
      );
    } on ApiException catch (error) {
      if (error.status == 404) return null;
      rethrow;
    }
  }

  Future<void> writeReview(String bookingId, int rating, String text) =>
      _api.post('${_path(bookingId)}/review', {
        'rating': rating,
        'text': text.trim(),
      });
}
