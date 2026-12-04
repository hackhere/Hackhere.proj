import 'package:flutter_test/flutter_test.dart';
import 'package:hotel_booking/app/app.dart';
import 'package:hotel_booking/core/constants/app_strings.dart';
import 'package:hotel_booking/features/placeholder/coming_soon_screen.dart';
import 'package:material_ui/material_ui.dart';

Future<void> pumpHome(
  WidgetTester tester, {
  Size size = const Size(1440, 900),
  double textScale = 1,
}) async {
  tester.view
    ..physicalSize = size
    ..devicePixelRatio = 1;
  tester.platformDispatcher.textScaleFactorTestValue = textScale;
  addTearDown(tester.view.reset);
  addTearDown(tester.platformDispatcher.clearAllTestValues);
  await tester.pumpWidget(const HotelBookingApp());
  await tester.pumpAndSettle();
}

Future<void> tapVisible(WidgetTester tester, Finder finder) async {
  await Scrollable.ensureVisible(tester.element(finder), alignment: 0.5);
  await tester.pumpAndSettle();
  await tester.tap(finder);
  await tester.pumpAndSettle();
}

void main() {
  group('lays out without overflow', () {
    const sizes = {
      'small phone': Size(320, 640),
      'Android phone': Size(360, 800),
      'iPhone': Size(393, 852),
      'phone landscape': Size(852, 393),
      'tablet': Size(768, 1024),
      'tablet landscape': Size(1080, 810),
      'laptop': Size(1180, 800),
      'desktop': Size(1440, 900),
      'wide desktop': Size(1920, 1080),
    };
    for (final MapEntry(key: name, value: size) in sizes.entries) {
      testWidgets(name, (tester) async {
        await pumpHome(tester, size: size);
        expect(tester.takeException(), isNull);
        for (final title in [AppStrings.heroTitle, AppStrings.offersTitle]) {
          expect(find.text(title), findsOneWidget);
        }
      });
    }

    testWidgets('phone with larger text', (tester) async {
      await pumpHome(tester, size: const Size(393, 852), textScale: 1.3);
      expect(tester.takeException(), isNull);
    });
  });

  testWidgets('search needs a destination, then passes the criteria on', (
    tester,
  ) async {
    await pumpHome(tester);
    await tester.tap(find.text('Search Hotels'));
    await tester.pumpAndSettle();
    expect(find.text('ENTER A CITY OR DESTINATION'), findsOneWidget);

    await tester.enterText(find.byType(TextField).first, 'go');
    await tester.pumpAndSettle();
    await tester.tap(find.text('Goa'));
    await tester.pumpAndSettle();
    await tester.tap(find.byTooltip('Choose guests'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('3 Guests'));
    await tester.pumpAndSettle();
    expect(find.text('3 Guests'), findsOneWidget);

    await tester.tap(find.text('Search Hotels'));
    await tester.pumpAndSettle();
    expect(find.byType(ComingSoonScreen), findsOneWidget);
    expect(find.textContaining('Goa ·'), findsOneWidget);
    expect(find.textContaining('3 guests'), findsOneWidget);
  });

  testWidgets('check-in opens a date picker', (tester) async {
    await pumpHome(tester);
    await tester.tap(find.text('CHECK-IN'));
    await tester.pumpAndSettle();
    expect(find.byType(DatePickerDialog), findsOneWidget);
  });

  testWidgets('preferred location is optional and passed on', (tester) async {
    await pumpHome(tester);
    await tester.enterText(find.byType(TextField).first, 'Goa');
    await tester.enterText(find.byType(TextField).at(1), 'near the beach');
    await tester.tap(find.text('Search Hotels'));
    await tester.pumpAndSettle();
    expect(
      find.textContaining('Preferred location: near the beach'),
      findsOneWidget,
    );
  });

  testWidgets('an offer code can be copied', (tester) async {
    await pumpHome(tester);
    await tapVisible(tester, find.text('EARLY20'));
    expect(find.text('Code EARLY20 copied'), findsOneWidget);
  });

  testWidgets('an offer is passed on to the hotel search', (tester) async {
    await pumpHome(tester);
    await tapVisible(tester, find.text('View Hotels').first);
    expect(find.text('20% off with code EARLY20'), findsOneWidget);
  });

  testWidgets('phone menu lists the account pages', (tester) async {
    await pumpHome(tester, size: const Size(393, 852));
    await tester.tap(find.byTooltip('Open menu'));
    await tester.pumpAndSettle();
    expect(find.text('Location Preferences'), findsNothing);
    expect(find.text('Offers'), findsNothing);
    await tester.tap(find.text('Wishlist'));
    await tester.pumpAndSettle();
    expect(find.byType(Drawer), findsNothing);
    expect(find.text('Wishlist'), findsOneWidget);
    // Sample mode starts with an empty wishlist.
    expect(find.text('No saved hotels yet'), findsOneWidget);
  });

  testWidgets('bottom bar opens the search page', (tester) async {
    await pumpHome(tester, size: const Size(393, 852));
    await tester.tap(find.text('Search'));
    await tester.pumpAndSettle();
    expect(find.text('Hotel search'), findsOneWidget);
  });

  testWidgets('bottom bar opens AI chat', (tester) async {
    await pumpHome(tester, size: const Size(393, 852));
    await tester.tap(find.text('AI Chat'));
    await tester.pumpAndSettle();
    expect(find.text('AI chat'), findsOneWidget);
  });

  testWidgets('desktop uses the phone navigation', (tester) async {
    await pumpHome(tester);
    expect(find.byType(NavigationBar), findsOneWidget);
    await tester.tap(find.byTooltip('Open menu'));
    await tester.pumpAndSettle();
    expect(find.text('Wishlist'), findsOneWidget);
  });
}
