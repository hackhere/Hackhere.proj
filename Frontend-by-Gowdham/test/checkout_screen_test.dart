import 'package:flutter_test/flutter_test.dart';
import 'package:hotel_booking/core/api/api_exception.dart';
import 'package:hotel_booking/data/models/booking_request.dart';
import 'package:hotel_booking/data/models/checkout.dart';
import 'package:hotel_booking/features/checkout/screens/checkout_screen.dart';
import 'package:material_ui/material_ui.dart';

import 'test_app.dart';

final request = BookingRequest(
  hotelId: 'htl_tidewater_marina',
  hotelName: 'Tidewater Hotel',
  roomId: 'rm_tidewater_city',
  roomName: 'City View Twin',
  floor: 3,
  roomNumber: '305',
  checkIn: DateTime(2026, 12, 18),
  checkOut: DateTime(2026, 12, 20),
  rooms: 1,
  guests: 2,
  guest: const GuestDetails(
    fullName: 'Asha Raman',
    email: 'asha@example.com',
    phone: '9876543210',
  ),
  estimatedTotal: 12000,
);

Quote quote({String? offerCode}) => Quote(
  id: 'qte_1',
  nights: [
    (date: DateTime(2026, 12, 18), price: 6000),
    (date: DateTime(2026, 12, 19), price: 6000),
  ],
  subtotal: 12000,
  discount: offerCode == null ? 0 : 1200,
  taxes: 0,
  total: offerCode == null ? 12000 : 10800,
  offerCode: offerCode,
  refundable: true,
  cancellationPolicy: 'Free cancellation until 24 hours before check-in.',
  expiresAt: DateTime.now().add(const Duration(minutes: 15)),
  roomNumber: '305',
);

void main() {
  testWidgets('quote, offer, book, then confirm without paying', (
    tester,
  ) async {
    tester.view
      ..physicalSize = const Size(393, 1400)
      ..devicePixelRatio = 1;
    addTearDown(tester.view.reset);

    final offers = <String?>[];
    String? bookedWithKey;
    var myBookings = 0;
    await tester.pumpWidget(
      testApp(
        CheckoutScreen(
          request: request,
          onQuote: (_, code) async {
            offers.add(code);
            if (code == 'NOPE') {
              throw const ApiException(
                'offer_not_applicable',
                status: 400,
                message: "This code isn't valid.",
              );
            }
            return quote(offerCode: code == null || code.isEmpty ? null : code);
          },
          onBook: (quoteId, key) async {
            bookedWithKey = key;
            return BookedStay(
              id: 'bkg_1',
              reference: 'TV-ABC123',
              status: 'pendingPayment',
              total: 10800,
              payBy: DateTime.now().add(const Duration(minutes: 15)),
              roomNumber: '305',
            );
          },
          onConfirm: (id) async => const BookedStay(
            id: 'bkg_1',
            reference: 'TV-ABC123',
            status: 'upcoming',
            total: 10800,
            roomNumber: '305',
          ),
          onMyBookings: () => myBookings++,
          onHome: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('City View Twin · Room 305'), findsOneWidget);
    expect(find.text('₹12,000'), findsNWidgets(2)); // subtotal and total

    // A code that doesn't apply keeps the price and says why.
    await tester.enterText(find.byType(TextField), 'NOPE');
    await tester.tap(find.text('Apply'));
    await tester.pumpAndSettle();
    expect(find.text("This code isn't valid."), findsOneWidget);

    await tester.enterText(find.byType(TextField), 'WELCOME10');
    await tester.tap(find.text('Apply'));
    await tester.pumpAndSettle();
    expect(offers, [null, 'NOPE', 'WELCOME10']);
    expect(find.text('Offer WELCOME10'), findsOneWidget);
    expect(find.text('₹10,800'), findsOneWidget);

    await tester.tap(find.text('Book and hold my room'));
    await tester.pumpAndSettle();
    expect(bookedWithKey, hasLength(32));
    expect(find.text('Online payment is coming soon'), findsOneWidget);

    await tester.tap(find.text('Confirm booking without paying'));
    await tester.pumpAndSettle();
    expect(find.text("You're booked!"), findsOneWidget);
    expect(find.text('Booking TV-ABC123'), findsOneWidget);

    await tester.tap(find.text('View my bookings'));
    expect(myBookings, 1);
  });

  testWidgets('a sold-out room says so', (tester) async {
    await tester.pumpWidget(
      testApp(
        CheckoutScreen(
          request: request,
          onQuote: (_, _) async =>
              throw const ApiException('sold_out', status: 409),
          onBook: (_, _) async => throw UnimplementedError(),
          onConfirm: (_) async => throw UnimplementedError(),
          onMyBookings: () {},
          onHome: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.textContaining('just sold out'), findsOneWidget);
    expect(find.text('Try again'), findsOneWidget);
  });
}
