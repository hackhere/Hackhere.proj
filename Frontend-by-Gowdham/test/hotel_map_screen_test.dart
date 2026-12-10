import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hotel_booking/data/mock_data/sample_hotels.dart';
import 'package:hotel_booking/data/models/hotel.dart';
import 'package:hotel_booking/features/hotel_map/screens/hotel_map_screen.dart';
import 'package:latlong2/latlong.dart';
import 'package:material_ui/material_ui.dart';

import 'test_app.dart';

final goa = [
  for (final hotel in SampleHotels.all)
    if (hotel.city == 'Goa') hotel,
];

const json = {
  'id': 'h1',
  'name': 'Cliff Resort',
  'area': 'Vagator',
  'city': 'Goa',
  'rating': 4.8,
  'reviewCount': 10,
  'pricePerNight': 11500,
  'amenities': <String>[],
  'imageUrl': 'https://example.com/a.png',
};

Future<void> pumpMap(
  WidgetTester tester,
  List<Hotel> hotels, {
  Size size = const Size(393, 852),
  double textScale = 1,
  ValueChanged<Hotel>? onViewHotel,
}) async {
  tester.view
    ..physicalSize = size
    ..devicePixelRatio = 1;
  tester.platformDispatcher.textScaleFactorTestValue = textScale;
  addTearDown(tester.view.reset);
  addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
  await tester.pumpWidget(
    testApp(
      HotelMapScreen(
        hotels: hotels,
        destination: 'Goa',
        onViewHotel: onViewHotel ?? (_) {},
        onOpenLink: (_) {},
        showTiles: false,
      ),
    ),
  );
  await tester.pumpAndSettle();
}

void main() {
  test('reads the location, and copes without one', () {
    expect(Hotel.fromJson(json).location, isNull);
    final hotel = Hotel.fromJson({
      ...json,
      'location': {'latitude': 15, 'longitude': 73.7354},
    });
    expect(hotel.location, const LatLng(15, 73.7354));
  });

  testWidgets('a pin shows the hotel, and its card opens it', (tester) async {
    Hotel? opened;
    await pumpMap(tester, goa, onViewHotel: (hotel) => opened = hotel);
    expect(find.text('2 stays in Goa'), findsOneWidget);
    expect(find.text(goa.first.name), findsNothing);

    await tester.tap(find.byKey(ValueKey(goa.first.id)));
    await tester.pumpAndSettle();
    await tester.tap(find.text(goa.first.name));
    expect(opened, goa.first);
  });

  testWidgets('pins that overlap become one, which zooms in', (tester) async {
    // Two hotels in one city, and two further away.
    final chennai = SampleHotels.all.where((h) => h.city == 'Chennai').toList();
    await pumpMap(tester, [...goa, ...chennai]);
    expect(find.text('₹7,200'), findsNothing);

    await tester.tap(find.byKey(ValueKey(chennai.first.id)));
    await tester.pumpAndSettle();
    expect(find.text('2 stays'), findsNothing);
    expect(find.text('₹7,200'), findsOneWidget);
    await tester.tap(find.byKey(ValueKey(chennai.last.id)));
    await tester.pumpAndSettle();
    expect(find.text(chennai.last.name), findsOneWidget);
  });

  testWidgets('tapping the map closes the card', (tester) async {
    await pumpMap(tester, goa);
    await tester.tap(find.byKey(ValueKey(goa.last.id)));
    await tester.pumpAndSettle();
    expect(find.text(goa.last.name), findsOneWidget);
    await tester.tapAt(const Offset(30, 400));
    // The map first waits to see if it's a double tap.
    await tester.pump(const Duration(seconds: 1));
    await tester.pumpAndSettle();
    expect(find.text(goa.last.name), findsNothing);
  });

  testWidgets('pinching with two fingers zooms', (tester) async {
    await pumpMap(tester, SampleHotels.all);
    final centre = tester.getCenter(find.byType(FlutterMap));
    final left = await tester.startGesture(centre - const Offset(20, 0));
    final right = await tester.startGesture(centre + const Offset(20, 0));
    double zoom() =>
        MapCamera.of(tester.element(find.byType(MarkerLayer))).zoom;
    final start = zoom();
    for (var i = 0; i < 10; i++) {
      await left.moveBy(const Offset(-12, 0));
      await right.moveBy(const Offset(12, 0));
      await tester.pump();
    }
    await left.up();
    await right.up();
    await tester.pumpAndSettle();
    expect(zoom(), greaterThan(start + 1));
  });

  testWidgets('one hotel, and large text on a small phone', (tester) async {
    await pumpMap(
      tester,
      [goa.first],
      size: const Size(320, 640),
      textScale: 2,
    );
    await tester.tap(find.byKey(ValueKey(goa.first.id)));
    await tester.pumpAndSettle();
    expect(find.text(goa.first.name), findsOneWidget);
    expect(tester.takeException(), isNull);
    expect(find.text('1 stay in Goa'), findsOneWidget);
  });

  testWidgets('says so when no stay has a location', (tester) async {
    await pumpMap(tester, [Hotel.fromJson(json)]);
    expect(find.text("These stays can't be shown on a map"), findsOneWidget);
  });
}
