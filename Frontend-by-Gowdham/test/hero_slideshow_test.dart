import 'package:flutter_test/flutter_test.dart';
import 'package:hotel_booking/core/constants/app_assets.dart';
import 'package:hotel_booking/core/widgets/app_image.dart';
import 'package:hotel_booking/data/mock_data/sample_hotels.dart';
import 'package:hotel_booking/data/models/hotel.dart';
import 'package:hotel_booking/features/home/popular_cities.dart';
import 'package:hotel_booking/features/home/widgets/hero_section.dart';
import 'package:material_ui/material_ui.dart';

import 'test_app.dart';

Hotel hotel(String city, int reviews, {int price = 3000}) => Hotel(
  id: '$city$reviews',
  name: 'Hotel',
  area: 'Centre',
  city: city,
  rating: 4,
  reviewCount: reviews,
  pricePerNight: price,
  amenities: const [],
  image: AppAssets.hotelGoa,
);

final cities = PopularCity.rank(SampleHotels.all);

Future<void> pumpHero(
  WidgetTester tester, {
  bool still = false,
  ValueChanged<String>? onOpenCity,
}) async {
  tester.view
    ..physicalSize = const Size(393, 852)
    ..devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(
    testApp(
      Builder(
        builder: (context) => MediaQuery(
          data: MediaQuery.of(context).copyWith(disableAnimations: still),
          child: Scaffold(
            body: SingleChildScrollView(
              child: HeroSection(
                onSearch: (_) {},
                onOpenCity: onOpenCity ?? (_) {},
                cities: cities,
              ),
            ),
          ),
        ),
      ),
    ),
  );
  await tester.pumpAndSettle();
}

/// The photo on show.
String photo(WidgetTester tester) =>
    tester.widget<AppImage>(find.byType(AppImage)).source;

void main() {
  test('cities with the most guest reviews come first', () {
    final ranked = PopularCity.rank([
      hotel('Goa', 100),
      hotel('Mumbai', 250, price: 5200),
      hotel('Goa', 200),
    ]);
    expect(ranked.map((city) => city.name), ['Goa', 'Mumbai']);
    expect(ranked.last.title, 'Explore Mumbai.');
    expect(ranked.last.subtitle, '1 stay from ₹5,200 a night.');
    expect(ranked.last.photo, AppAssets.hotelGoa);
  });

  testWidgets('moves through the cities and back to the start', (tester) async {
    await pumpHero(tester);
    final panel = find.text('Search Hotels');
    final panelAt = tester.getTopLeft(panel);
    expect(photo(tester), AppAssets.heroBackground);
    // So that every fade below ends well before the next slide.
    await tester.pump(const Duration(milliseconds: 1500));
    for (final expected in [
      for (final city in cities) city.photo,
      AppAssets.heroBackground,
    ]) {
      await tester.pump(HeroSection.slideTime - const Duration(seconds: 1));
      await tester.pump(const Duration(seconds: 1));
      await tester.pump();
      expect(photo(tester), expected);
      expect(tester.getTopLeft(panel), panelAt);
    }
  });

  testWidgets('swipes both ways, and a tap opens the city', (tester) async {
    String? opened;
    await pumpHero(tester, still: true, onOpenCity: (city) => opened = city);
    final title = find.text(cities.first.title);

    await tester.fling(title, const Offset(-200, 0), 800);
    await tester.pumpAndSettle();
    expect(photo(tester), cities.first.photo);
    await tester.tap(title);
    expect(opened, cities.first.name);

    await tester.fling(title, const Offset(200, 0), 800);
    await tester.pumpAndSettle();
    expect(photo(tester), AppAssets.heroBackground);
  });

  testWidgets('stays put when animations are off', (tester) async {
    await pumpHero(tester, still: true);
    await tester.pump(HeroSection.slideTime * 2);
    await tester.pumpAndSettle();
    expect(photo(tester), AppAssets.heroBackground);
  });
}
