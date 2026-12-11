import 'package:flutter_test/flutter_test.dart';
import 'package:hotel_booking/core/api/api_exception.dart';
import 'package:hotel_booking/core/widgets/app_page_scaffold.dart';
import 'package:hotel_booking/data/mock_data/sample_bookings.dart';
import 'package:hotel_booking/data/mock_data/sample_hotels.dart';
import 'package:hotel_booking/data/mock_data/sample_notifications.dart';
import 'package:hotel_booking/features/bookings/screens/bookings_screen.dart';
import 'package:hotel_booking/features/notifications/screens/notifications_screen.dart';
import 'package:hotel_booking/features/wishlist/screens/wishlist_screen.dart';
import 'package:material_ui/material_ui.dart';

import 'test_app.dart';

final nav = AppNavigation(
  onHome: () {},
  onSearch: () {},
  onAiChat: () {},
  onOpenPage: (_) {},
);

Future<void> pump(WidgetTester tester, Widget page) async {
  tester.view
    ..physicalSize = const Size(393, 852)
    ..devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(testApp(page));
  await tester.pumpAndSettle();
}

void main() {
  group('My bookings', () {
    BookingsScreen page({bool needsLogin = false, VoidCallback? onLogIn}) =>
        BookingsScreen(
          onLoad: () async => SampleBookings.all(),
          onViewHotel: (_) {},
          onFindHotels: () {},
          onLogIn: onLogIn ?? () {},
          navigation: nav,
          needsLogin: needsLogin,
        );

    testWidgets('splits upcoming and past stays', (tester) async {
      await pump(tester, page());
      expect(find.text('Upcoming (1)'), findsOneWidget);
      expect(find.text('Past (2)'), findsOneWidget);
      expect(find.text('Palmera Cliff Resort'), findsOneWidget);
      await tester.tap(find.text('Past (2)'));
      await tester.pumpAndSettle();
      expect(find.text('Cancelled'), findsOneWidget);
    });

    testWidgets('shows an error with retry', (tester) async {
      var calls = 0;
      await pump(
        tester,
        BookingsScreen(
          onLoad: () async {
            if (calls++ == 0) throw const ApiException('server_error');
            return const [];
          },
          onViewHotel: (_) {},
          onFindHotels: () {},
          onLogIn: () {},
          navigation: nav,
        ),
      );
      expect(find.text("We couldn't load your bookings"), findsOneWidget);
      await tester.tap(find.text('Try again'));
      await tester.pumpAndSettle();
      expect(find.text('No upcoming trips'), findsOneWidget);
    });

    testWidgets('asks to log in without loading', (tester) async {
      var loggedIn = false;
      await pump(
        tester,
        page(needsLogin: true, onLogIn: () => loggedIn = true),
      );
      expect(find.text('Log in to see your bookings'), findsOneWidget);
      await tester.tap(find.text('Log in'));
      expect(loggedIn, isTrue);
    });
  });

  group('Wishlist', () {
    testWidgets('lists saved hotels and removes one', (tester) async {
      final removed = [];
      await pump(
        tester,
        WishlistScreen(
          hotels: SampleHotels.all.take(2).toList(),
          onRemove: removed.add,
          onView: (_) {},
          onRetry: () async {},
          onFindHotels: () {},
          onLogIn: () {},
          navigation: nav,
        ),
      );
      expect(find.text('2 saved hotels'), findsOneWidget);
      await tester.tap(find.byIcon(Icons.favorite_rounded).first);
      expect(removed, [SampleHotels.all.first]);
    });

    testWidgets('empty state leads to search', (tester) async {
      var searched = false;
      await pump(
        tester,
        WishlistScreen(
          hotels: const [],
          onRemove: (_) {},
          onView: (_) {},
          onRetry: () async {},
          onFindHotels: () => searched = true,
          onLogIn: () {},
          navigation: nav,
        ),
      );
      await tester.tap(find.text('Find hotels'));
      expect(searched, isTrue);
    });
  });

  group('Notifications', () {
    testWidgets('marks one and then all as read', (tester) async {
      final marked = <String>[];
      var all = false;
      await pump(
        tester,
        NotificationsScreen(
          onLoad: () async => SampleNotifications.all(),
          onMarkRead: (id) async => marked.add(id),
          onMarkAllRead: () async => all = true,
          onLogIn: () {},
          navigation: nav,
        ),
      );
      await tester.tap(find.text('Your Goa trip is confirmed'));
      await tester.pumpAndSettle();
      expect(marked, ['n-1']);
      await tester.tap(find.byTooltip('Mark all as read'));
      await tester.pumpAndSettle();
      expect(all, isTrue);
      expect(find.byTooltip('Mark all as read'), findsNothing);
    });

    testWidgets('puts a notification back as unread if marking fails', (
      tester,
    ) async {
      await pump(
        tester,
        NotificationsScreen(
          onLoad: () async => SampleNotifications.all(),
          onMarkRead: (_) async => throw const ApiException('network'),
          onMarkAllRead: () async {},
          onLogIn: () {},
          navigation: nav,
        ),
      );
      await tester.tap(find.text('Your Goa trip is confirmed'));
      await tester.pumpAndSettle();
      expect(find.text("Couldn't mark as read. Try again."), findsOneWidget);
      expect(find.bySemanticsLabel(RegExp('^Unread')), findsNWidgets(2));
    });
  });
}
