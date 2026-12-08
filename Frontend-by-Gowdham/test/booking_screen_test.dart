import 'package:flutter_test/flutter_test.dart';
import 'package:hotel_booking/data/models/app_user.dart';
import 'package:hotel_booking/data/models/booking_request.dart';
import 'package:hotel_booking/data/models/hotel_details.dart';
import 'package:hotel_booking/data/models/hotel_search_query.dart';
import 'package:hotel_booking/features/booking/screens/booking_screen.dart';
import 'package:material_ui/material_ui.dart';

import 'test_app.dart';

const _room = HotelRoom(
  id: 'rm_std',
  name: 'Standard Room',
  maxGuests: 2,
  beds: '1 queen bed',
  pricePerNight: 5200,
  refundable: true,
  cancellationPolicy: 'Free cancellation until 24 hours before check-in.',
  inclusions: [RoomInclusion.wifi],
  availability: RoomAvailability.available,
);

final _query = HotelSearchQuery(
  destination: 'Chennai',
  checkIn: DateTime(2027, 1, 10),
  checkOut: DateTime(2027, 1, 12),
  rooms: 1,
  guests: 2,
);

const _user = AppUser(
  id: 'u1',
  fullName: 'Asha Kumar',
  email: 'asha@example.com',
  phone: '9123456780',
);

Widget _screen({
  HotelRoom room = _room,
  HotelSearchQuery? query,
  AppUser? user,
  bool needsLogin = false,
  VoidCallback? onLogIn,
  ValueChanged<BookingRequest>? onContinue,
}) => testApp(
  BookingScreen(
    hotelId: 'htl_marina',
    hotelName: 'Marina Lights Hotel',
    destination: 'Chennai',
    room: room,
    floor: 2,
    roomNumber: '204',
    query: query,
    user: user,
    needsLogin: needsLogin,
    onPrice: (_) async => room,
    onLogIn: onLogIn ?? () {},
    onContinue: onContinue ?? (_) {},
  ),
);

Future<void> _pump(
  WidgetTester tester,
  Widget screen, {
  Size size = const Size(393, 852),
}) async {
  tester.view
    ..physicalSize = size
    ..devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(screen);
  await tester.pumpAndSettle();
}

Future<void> _tap(WidgetTester tester, Finder finder) async {
  FocusManager.instance.primaryFocus?.unfocus();
  await tester.pumpAndSettle();
  await tester.ensureVisible(finder);
  await tester.pumpAndSettle();
  await tester.tap(finder);
  await tester.pumpAndSettle();
}

Finder _field(String label) => find.widgetWithText(TextFormField, label);

void main() {
  for (final size in const [Size(320, 640), Size(393, 852), Size(1440, 900)]) {
    testWidgets('lays out at $size', (tester) async {
      await _pump(
        tester,
        _screen(query: _query, user: _user),
        size: size,
      );
      expect(tester.takeException(), isNull);
      await tester.scrollUntilVisible(
        find.text('Continue to payment'),
        300,
        scrollable: find.byType(Scrollable).first,
      );
      expect(tester.takeException(), isNull);
    });
  }

  testWidgets('sums up the room, stay, policy and price', (tester) async {
    await _pump(tester, _screen(query: _query, user: _user));
    expect(find.text('Marina Lights Hotel'), findsOneWidget);
    expect(find.text('Standard Room · Room 204, floor 2'), findsOneWidget);
    expect(find.textContaining('2 nights'), findsWidgets);
    expect(
      find.text('Free cancellation until 24 hours before check-in.'),
      findsOneWidget,
    );
    expect(find.text('Free Wi-Fi'), findsOneWidget);
    expect(find.text('₹5,200 × 2 nights'), findsOneWidget);
    expect(find.text('Estimated total'), findsOneWidget);
    expect(find.text('₹10,400'), findsNWidgets(2));
    // No made-up taxes.
    expect(find.textContaining('GST'), findsNothing);
    expect(find.textContaining('Tax'), findsNothing);
  });

  testWidgets('fills in the logged-in guest and continues with the request', (
    tester,
  ) async {
    BookingRequest? sent;
    await _pump(
      tester,
      _screen(query: _query, user: _user, onContinue: (r) => sent = r),
    );
    await tester.enterText(
      _field('Special requests (optional)'),
      'Late arrival',
    );
    await _tap(tester, find.text('Continue to payment'));

    expect(sent, isNotNull);
    expect(sent!.guest.fullName, 'Asha Kumar');
    expect(sent!.guest.email, 'asha@example.com');
    expect(sent!.guest.phone, '9123456780');
    expect(sent!.guest.specialRequests, 'Late arrival');
    expect(sent!.roomNumber, '204');
    expect(sent!.floor, 2);
    expect(sent!.nights, 2);
    expect(sent!.estimatedTotal, 10400);
  });

  testWidgets('checks the guest details before continuing', (tester) async {
    BookingRequest? sent;
    await _pump(tester, _screen(query: _query, onContinue: (r) => sent = r));
    await _tap(tester, find.text('Continue to payment'));
    expect(sent, isNull);
    expect(find.text("Enter the guest's full name"), findsOneWidget);
    expect(find.text('Enter your email address'), findsOneWidget);
    expect(find.text('Enter your phone number'), findsOneWidget);

    await tester.enterText(_field('Full name'), 'Ravi Shankar');
    await tester.enterText(_field('Email address'), 'ravi@example');
    await tester.enterText(_field('Phone number'), '12345');
    await _tap(tester, find.text('Continue to payment'));
    expect(sent, isNull);
    expect(find.text('Enter a valid email address'), findsOneWidget);
    expect(find.text('Enter a valid 10-digit mobile number'), findsOneWidget);
  });

  testWidgets('asks to log in, then fills in the empty fields', (tester) async {
    var askedToLogIn = false;
    await _pump(
      tester,
      _screen(
        query: _query,
        needsLogin: true,
        onLogIn: () => askedToLogIn = true,
      ),
    );
    expect(find.text('Continue to payment'), findsNothing);
    await tester.enterText(_field('Full name'), 'Someone Else');
    await _tap(tester, find.text('Log in to book'));
    expect(askedToLogIn, isTrue);

    await tester.pumpWidget(_screen(query: _query, user: _user));
    await tester.pumpAndSettle();
    expect(find.text('Continue to payment'), findsOneWidget);
    // What was typed stays; the rest comes from the account.
    expect(find.text('Someone Else'), findsOneWidget);
    expect(find.text('asha@example.com'), findsOneWidget);
  });

  testWidgets('without dates there is no price and no way on', (tester) async {
    await _pump(tester, _screen(user: _user));
    expect(find.text('Add dates'), findsOneWidget);
    expect(find.text('Add your dates to see the price.'), findsOneWidget);
    final button = find.text('Continue to payment');
    await tester.ensureVisible(button);
    final pressed = tester
        .widgetList<ButtonStyleButton>(
          find.ancestor(
            of: button,
            matching: find.bySubtype<ButtonStyleButton>(),
          ),
        )
        .first;
    expect(pressed.onPressed, isNull);
  });

  testWidgets('a sold-out room cannot go on to payment', (tester) async {
    BookingRequest? sent;
    await _pump(
      tester,
      _screen(
        room: const HotelRoom(
          id: 'rm_std',
          name: 'Standard Room',
          maxGuests: 2,
          beds: '1 queen bed',
          pricePerNight: 5200,
          refundable: true,
          availability: RoomAvailability.soldOut,
        ),
        query: _query,
        user: _user,
        onContinue: (r) => sent = r,
      ),
    );
    expect(
      find.text('This room type is sold out for these dates. Try other dates.'),
      findsOneWidget,
    );
    await _tap(tester, find.text('Continue to payment'));
    expect(sent, isNull);
  });

  testWidgets('with two rooms, the hotel assigns the other', (tester) async {
    final twoRooms = HotelSearchQuery(
      destination: 'Chennai',
      checkIn: DateTime(2027, 1, 10),
      checkOut: DateTime(2027, 1, 12),
      rooms: 2,
      guests: 4,
    );
    await _pump(tester, _screen(query: twoRooms, user: _user));
    expect(
      find.text(
        'You picked room 204. The hotel assigns the other room of the '
        'same type.',
      ),
      findsOneWidget,
    );
    expect(find.text('₹5,200 × 2 nights × 2 rooms'), findsOneWidget);
    expect(find.text('₹20,800'), findsNWidgets(2));
  });
}
