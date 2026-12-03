import 'package:flutter_test/flutter_test.dart';
import 'package:hotel_booking/app/app.dart';
import 'package:hotel_booking/core/constants/app_strings.dart';
import 'package:hotel_booking/features/home/widgets/hotel_model_viewer.dart';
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
  setUpAll(() {
    HotelModelViewer.debugDisableViewer = true;
  });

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
        for (final title in [
          AppStrings.heroTitle,
          AppStrings.featuredTitle,
          AppStrings.threeDTitle,
          AppStrings.panoramaTitle,
          AppStrings.assistantTitle,
          AppStrings.whyTitle,
        ]) {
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

  testWidgets('favourite toggles', (tester) async {
    await pumpHome(tester);
    await tapVisible(tester, find.byTooltip('Save Coral House to favourites'));
    expect(
      find.byTooltip('Remove Coral House from favourites'),
      findsOneWidget,
    );
  });

  testWidgets('a suggested prompt shows its sample answer', (tester) async {
    await pumpHome(tester);
    await tapVisible(tester, find.text('Show luxury hotels under ₹5,000.'));
    expect(find.textContaining('₹4,800 per night'), findsOneWidget);
    expect(find.text('These two put you close to the sea:'), findsNothing);
  });

  testWidgets('navigation scrolls to its section', (tester) async {
    await pumpHome(tester);
    await tester.tap(find.text('AI Assistant'));
    await tester.pumpAndSettle();
    final top = tester.getTopLeft(find.text(AppStrings.assistantTitle)).dy;
    expect(top, inInclusiveRange(76, 900));
  });

  testWidgets('phone menu opens and scrolls to a section', (tester) async {
    await pumpHome(tester, size: const Size(393, 852));
    await tester.tap(find.byTooltip('Open menu'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('3D Experiences'));
    await tester.pumpAndSettle();
    expect(find.byType(Drawer), findsNothing);
    final box = tester.getTopLeft(find.text(AppStrings.threeDTitle)).dy;
    expect(box, inInclusiveRange(76, 852));
  });
}
