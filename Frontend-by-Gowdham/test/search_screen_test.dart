import 'package:flutter_test/flutter_test.dart';
import 'package:hotel_booking/data/mock_data/sample_hotels.dart';
import 'package:hotel_booking/data/models/hotel.dart';
import 'package:hotel_booking/data/models/hotel_search_criteria.dart';
import 'package:hotel_booking/data/models/hotel_search_query.dart';
import 'package:hotel_booking/features/search/screens/search_screen.dart';
import 'package:material_ui/material_ui.dart';

import 'test_app.dart';

Future<void> pumpSearch(
  WidgetTester tester,
  Future<List<Hotel>> Function(HotelSearchQuery) onSearch, {
  Size size = const Size(393, 852),
  void Function(List<Hotel>, HotelSearchQuery)? onShowMap,
  HotelSearchCriteria? initial,
}) async {
  tester.view
    ..physicalSize = size
    ..devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(
    testApp(
      SearchScreen(
        initial: initial,
        onSearch: onSearch,
        onViewHotel: (_, _) {},
        onShowMap: onShowMap ?? (_, _) {},
        onHome: () {},
        onAiChat: () {},
        onOpenPage: (_) {},
        savedIds: const {},
        onToggleSaved: (_) {},
      ),
    ),
  );
  await tester.pump(const Duration(seconds: 1));
  await tester.pumpAndSettle();
}

void main() {
  test('reads how far a result is from the preferred location', () {
    Map<String, dynamic> json(Object? nearby) => {
      'id': 'h',
      'name': 'H',
      'area': 'Vagator',
      'city': 'Goa',
      'rating': 4.5,
      'reviewCount': 10,
      'pricePerNight': 5000,
      'amenities': const [],
      'imageUrl': 'https://example.com/h.jpg',
      'nearby': nearby,
    };
    expect(
      Hotel.fromJson(json({'name': 'Baga Beach', 'distanceKm': 5})).nearby,
      (name: 'Baga Beach', distanceKm: 5.0),
    );
    expect(Hotel.fromJson(json(null)).nearby, isNull);
  });

  testWidgets('preferred location is sent, shown and can be removed', (
    tester,
  ) async {
    final asked = <String>[];
    final hotel = SampleHotels.all.first;
    await pumpSearch(
      tester,
      (query) async {
        asked.add(query.near);
        return [
          Hotel(
            id: hotel.id,
            name: hotel.name,
            area: hotel.area,
            city: hotel.city,
            rating: hotel.rating,
            reviewCount: hotel.reviewCount,
            pricePerNight: hotel.pricePerNight,
            amenities: hotel.amenities,
            image: hotel.image,
            nearby: query.near.isEmpty
                ? null
                : (name: 'Baga Beach', distanceKm: 5.1),
          ),
        ];
      },
      initial: HotelSearchCriteria(
        destination: 'Goa',
        checkIn: DateTime(2026, 12, 20),
        checkOut: DateTime(2026, 12, 22),
        rooms: 1,
        guests: 2,
        preferredLocation: 'baga beach',
      ),
    );
    expect(asked, ['baga beach']);
    expect(find.text('Near baga beach'), findsOneWidget);
    expect(find.text('5.1 km from Baga Beach'), findsOneWidget);
    expect(find.textContaining('None of these stays are near'), findsNothing);

    await tester.tap(find.byTooltip('Remove preferred location'));
    await tester.pumpAndSettle();
    expect(asked, ['baga beach', '']);
    expect(find.text('Near baga beach'), findsNothing);
    expect(find.text('5.1 km from Baga Beach'), findsNothing);
  });

  testWidgets('says when no stay is near the preferred location', (
    tester,
  ) async {
    await pumpSearch(
      tester,
      (_) async => SampleHotels.all.take(2).toList(),
      initial: HotelSearchCriteria(
        destination: 'Bangalore',
        checkIn: DateTime(2026, 12, 20),
        checkOut: DateTime(2026, 12, 22),
        rooms: 1,
        guests: 2,
        preferredLocation: 'Lalbagh',
      ),
    );
    expect(find.text('Near Lalbagh'), findsOneWidget);
    expect(
      find.text(
        'None of these stays are near "Lalbagh", so they are in the usual '
        'order.',
      ),
      findsOneWidget,
    );
  });

  for (final size in const [Size(320, 640), Size(1440, 900)]) {
    testWidgets('lays out at $size', (tester) async {
      await pumpSearch(tester, SampleHotels.search, size: size);
      expect(tester.takeException(), isNull);
      expect(find.text('8 stays in all destinations'), findsOneWidget);
    });
  }

  testWidgets('Map opens the results on screen', (tester) async {
    List<Hotel>? mapped;
    HotelSearchQuery? mappedQuery;
    await pumpSearch(
      tester,
      SampleHotels.search,
      onShowMap: (hotels, query) {
        mapped = hotels;
        mappedQuery = query;
      },
    );
    await tester.enterText(find.byType(TextField), 'Goa');
    await tester.pump(const Duration(seconds: 2));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Map'));
    expect(mapped!.map((hotel) => hotel.city).toSet(), {'Goa'});
    expect(mapped, hasLength(2));
    expect(mappedQuery!.destination, 'Goa');
  });

  testWidgets('Map is off when nothing was found', (tester) async {
    var opened = false;
    await pumpSearch(
      tester,
      (_) async => const <Hotel>[],
      onShowMap: (_, _) => opened = true,
    );
    final button = find.ancestor(
      of: find.text('Map'),
      matching: find.byWidgetPredicate((widget) => widget is ButtonStyleButton),
    );
    expect(tester.widget<ButtonStyleButton>(button).enabled, isFalse);
    await tester.tap(find.text('Map'), warnIfMissed: false);
    expect(opened, isFalse);
  });

  testWidgets('typing a destination searches for it', (tester) async {
    HotelSearchQuery? last;
    await pumpSearch(tester, (query) {
      last = query;
      return SampleHotels.search(query);
    });
    await tester.enterText(find.byType(TextField), 'Goa');
    await tester.pump(const Duration(seconds: 2));
    await tester.pumpAndSettle();
    expect(last!.destination, 'Goa');
    expect(find.text('2 stays in Goa'), findsOneWidget);
  });

  testWidgets('no matches offers all destinations', (tester) async {
    await pumpSearch(tester, SampleHotels.search);
    await tester.enterText(find.byType(TextField), 'Atlantis');
    await tester.pump(const Duration(seconds: 2));
    await tester.pumpAndSettle();
    expect(find.text('No stays match your search'), findsOneWidget);
    await tester.tap(find.text('Show all destinations'));
    await tester.pump(const Duration(seconds: 1));
    await tester.pumpAndSettle();
    expect(find.text('8 stays in all destinations'), findsOneWidget);
  });

  testWidgets('an error offers Try again', (tester) async {
    var fail = true;
    await pumpSearch(tester, (query) async {
      if (fail) throw Exception('offline');
      return SampleHotels.all;
    });
    expect(find.text("We couldn't load hotels"), findsOneWidget);
    fail = false;
    await tester.tap(find.text('Try again'));
    await tester.pumpAndSettle();
    expect(find.text('8 stays in all destinations'), findsOneWidget);
  });
}
