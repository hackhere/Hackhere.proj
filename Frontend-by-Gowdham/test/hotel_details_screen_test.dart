import 'package:flutter_test/flutter_test.dart';
import 'package:hotel_booking/core/api/api_exception.dart';
import 'package:hotel_booking/data/models/chat_message.dart';
import 'package:hotel_booking/data/models/hotel.dart';
import 'package:hotel_booking/data/models/hotel_details.dart';
import 'package:hotel_booking/data/models/hotel_search_query.dart';
import 'package:hotel_booking/data/models/tour.dart';
import 'package:hotel_booking/features/hotel_details/screens/hotel_details_screen.dart';
import 'package:material_ui/material_ui.dart';

import 'test_app.dart';

const _hotel = Hotel(
  id: 'htl_palmera_cliff',
  name: 'Palmera Cliff Resort',
  area: 'Vagator',
  city: 'Goa',
  rating: 4.8,
  reviewCount: 2310,
  pricePerNight: 11500,
  amenities: [HotelAmenity.pool, HotelAmenity.spa],
  image: 'https://example.com/cover.jpg',
);

HotelDetails details({
  bool has360 = false,
  bool has3d = false,
  List<HotelRoom>? rooms,
}) => HotelDetails(
  hotel: _hotel,
  address: 'Ozran Beach Road, Vagator, Goa 403509',
  latitude: 15.6012,
  longitude: 73.7354,
  description: 'Cliffside rooms above Ozran beach.\nSunset deck.',
  photos: const [
    HotelPhoto(image: 'https://example.com/cover.jpg', caption: 'Pool'),
    HotelPhoto(image: 'https://example.com/lobby.jpg'),
  ],
  checkInTime: '15:00',
  checkOutTime: '11:00',
  policies: const ['Pets are not allowed.'],
  rooms:
      rooms ??
      const [
        HotelRoom(
          id: 'rm_deluxe',
          name: 'Deluxe Sea View',
          maxGuests: 2,
          beds: '1 king bed',
          pricePerNight: 11500,
          refundable: true,
          cancellationPolicy:
              'Free cancellation until 48 hours before check-in.',
        ),
      ],
  has360: has360,
  has3d: has3d,
);

const _noReviews = HotelReviews(rating: 4.8, reviewCount: 2310, reviews: []);

const _lobby = TourCard(
  id: 'tour_lobby',
  kind: TourKind.panorama,
  title: 'Lobby',
  posterUrl: 'https://example.com/lobby-poster.jpg',
);
const _room3d = TourCard(
  id: 'tour_room',
  kind: TourKind.model,
  title: 'Sample 3D room',
  posterUrl: 'https://example.com/room-poster.png',
  roomId: 'rm_deluxe',
  sample: true,
);

HotelTour tourFile(String id) => HotelTour(
  card: id == _room3d.id ? _room3d : _lobby,
  fileUrl: 'https://example.com/$id.file',
  initialHeading: 90,
);

Future<void> pumpDetails(
  WidgetTester tester, {
  Future<HotelDetails> Function(String, HotelSearchQuery?)? onLoad,
  Future<HotelReviews> Function(String)? onLoadReviews,
  Future<ChatMessage> Function(String, List<ChatMessage>)? onAsk,
  Future<bool> Function(String)? onCheckAsk,
  Future<List<TourCard>> Function(String)? onLoadTours,
  ValueChanged<Uri>? onOpenMaps,
  HotelSearchQuery? query,
  Size size = const Size(393, 852),
}) async {
  tester.view
    ..physicalSize = size
    ..devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(
    testApp(
      HotelDetailsScreen(
        hotelId: 'htl_palmera_cliff',
        title: 'Palmera Cliff Resort',
        query: query,
        onLoad: onLoad ?? (_, _) async => details(),
        onLoadReviews: onLoadReviews ?? (_) async => _noReviews,
        onAsk:
            onAsk ??
            (_, _) async => const ChatMessage.assistant('Check-in is at 3 pm.'),
        onOpenMaps: onOpenMaps ?? (_) {},
        savedIds: const {},
        onToggleSaved: (_) {},
        onCheckAsk: onCheckAsk ?? (_) async => true,
        onLoadTours: onLoadTours ?? (_) async => const [_lobby, _room3d],
        onLoadTour: (id) async => tourFile(id),
        showMapTiles: false,
        viewerBuilder: (_, tour, alt) =>
            Text('viewer ${tour.fileUrl}', semanticsLabel: alt),
      ),
    ),
  );
  await tester.pumpAndSettle();
}

Future<void> scrollTo(WidgetTester tester, Finder finder) async {
  await tester.scrollUntilVisible(
    finder,
    300,
    scrollable: find.byType(Scrollable).first,
  );
  await tester.pumpAndSettle();
}

void main() {
  for (final size in const [Size(320, 640), Size(393, 852), Size(1440, 900)]) {
    testWidgets('lays out every section at $size', (tester) async {
      await pumpDetails(tester, size: size);
      expect(tester.takeException(), isNull);
      for (final title in [
        'About this hotel',
        'Rooms',
        'Reviews',
        'Location',
        'Ask about this hotel',
      ]) {
        await scrollTo(tester, find.text(title).first);
        expect(tester.takeException(), isNull);
      }
    });
  }

  testWidgets('shows the photos, name and price', (tester) async {
    await pumpDetails(tester);
    expect(find.text('1 / 2 · Pool'), findsOneWidget);
    expect(find.text('Palmera Cliff Resort'), findsWidgets);
    expect(find.text('₹11,500'), findsWidgets);
    expect(find.text('Usual price from'), findsOneWidget);
  });

  testWidgets('no 360° or 3D section without has360 or has3d', (tester) async {
    var asked = false;
    await pumpDetails(
      tester,
      onLoadTours: (_) async {
        asked = true;
        return const [_lobby];
      },
    );
    await scrollTo(tester, find.text('Location'));
    expect(find.text('360° and 3D'), findsNothing);
    expect(asked, isFalse);
  });

  testWidgets('shows the tours, fetching a file when one opens', (
    tester,
  ) async {
    await pumpDetails(tester, onLoad: (_, _) async => details(has360: true));
    await scrollTo(
      tester,
      find.text('viewer https://example.com/tour_lobby.file'),
    );
    expect(find.text('360° and 3D'), findsOneWidget);
    expect(find.text('Drag to look around.'), findsOneWidget);
    expect(find.text('Sample: not this hotel'), findsNothing);

    await tester.tap(find.text('Sample 3D room (sample)'));
    await tester.pumpAndSettle();
    expect(
      find.text('viewer https://example.com/tour_room.file'),
      findsOneWidget,
    );
    expect(find.text('Sample: not this hotel'), findsOneWidget);
    expect(
      find.text('Drag to turn the model. Pinch or scroll to zoom.'),
      findsOneWidget,
    );
    expect(find.bySemanticsLabel('3D model: Sample 3D room'), findsOneWidget);
  });

  testWidgets('a tour list that fails can be retried', (tester) async {
    var fail = true;
    await pumpDetails(
      tester,
      onLoad: (_, _) async => details(has3d: true),
      onLoadTours: (_) async {
        if (fail) throw const ApiException(ApiException.network);
        return const [_room3d];
      },
    );
    await scrollTo(tester, find.text("We couldn't load the tours."));
    fail = false;
    await tester.tap(find.text('Try again'));
    await tester.pumpAndSettle();
    expect(
      find.text('viewer https://example.com/tour_room.file'),
      findsOneWidget,
    );
  });

  testWidgets('reviews and Ask are hidden while the backend lacks them', (
    tester,
  ) async {
    await pumpDetails(
      tester,
      onLoadReviews: (_) async =>
          throw const ApiException(ApiException.notSupported, status: 404),
      onCheckAsk: (_) async => false,
    );
    await scrollTo(tester, find.text('Open in Maps'));
    expect(find.text('Reviews'), findsNothing);
    expect(find.text('Ask about this hotel'), findsNothing);
    expect(find.text("We couldn't load the reviews."), findsNothing);
  });

  testWidgets('passes the search to the backend and shows availability', (
    tester,
  ) async {
    HotelSearchQuery? asked;
    final query = HotelSearchQuery(
      destination: 'Goa',
      checkIn: DateTime(2026, 12, 10),
      checkOut: DateTime(2026, 12, 12),
      rooms: 1,
      guests: 3,
    );
    await pumpDetails(
      tester,
      query: query,
      onLoad: (_, q) async {
        asked = q;
        return details(
          rooms: const [
            HotelRoom(
              id: 'rm_villa',
              name: 'Cliff Villa',
              maxGuests: 4,
              beds: '2 king beds',
              pricePerNight: 20000,
              refundable: false,
              availability: RoomAvailability.available,
            ),
            HotelRoom(
              id: 'rm_deluxe',
              name: 'Deluxe Sea View',
              maxGuests: 2,
              beds: '1 king bed',
              pricePerNight: 12650,
              refundable: true,
              availability: RoomAvailability.tooSmall,
            ),
          ],
        );
      },
    );
    expect(asked, same(query));
    expect(find.text('From, for your dates'), findsOneWidget);
    await scrollTo(tester, find.text('Too small for 3 guests'));
    expect(find.text('Available'), findsOneWidget);
    expect(find.text('Non-refundable'), findsOneWidget);
  });

  testWidgets('says when there are no written reviews', (tester) async {
    await pumpDetails(tester);
    await scrollTo(tester, find.text('No reviews yet'));
    expect(find.text('From 2310 ratings'), findsOneWidget);
  });

  testWidgets('a review that fails to load can be retried', (tester) async {
    var fail = true;
    await pumpDetails(
      tester,
      onLoadReviews: (_) async {
        if (fail) throw const ApiException(ApiException.network);
        return _noReviews;
      },
    );
    await scrollTo(tester, find.text("We couldn't load the reviews."));
    fail = false;
    await tester.tap(find.text('Try again'));
    await tester.pumpAndSettle();
    expect(find.text('No reviews yet'), findsOneWidget);
  });

  testWidgets('Open in Maps opens directions to the hotel', (tester) async {
    Uri? opened;
    await pumpDetails(tester, onOpenMaps: (uri) => opened = uri);
    await scrollTo(tester, find.text('Open in Maps'));
    await tester.tap(find.text('Open in Maps'));
    expect(opened!.host, 'www.google.com');
    expect(opened!.queryParameters['query'], '15.6012,73.7354');
  });

  testWidgets('a suggested question gets an answer', (tester) async {
    List<ChatMessage>? sent;
    await pumpDetails(
      tester,
      onAsk: (id, messages) async {
        sent = messages;
        return const ChatMessage.assistant('Check-in is at 3 pm.');
      },
    );
    await scrollTo(tester, find.text('What time is check-in?'));
    await tester.tap(find.text('What time is check-in?'));
    await tester.pumpAndSettle();
    expect(sent!.single.text, 'What time is check-in?');
    expect(find.text('Check-in is at 3 pm.'), findsOneWidget);
  });

  testWidgets('a failed answer can be retried', (tester) async {
    var calls = 0;
    await pumpDetails(
      tester,
      onAsk: (_, _) async {
        if (++calls == 1) throw const ApiException(ApiException.network);
        return const ChatMessage.assistant('Yes, there is parking.');
      },
    );
    await scrollTo(tester, find.text('Is there parking?'));
    await tester.tap(find.text('Is there parking?'));
    await tester.pumpAndSettle();
    expect(find.text("We couldn't get an answer."), findsOneWidget);
    await tester.tap(find.text('Try again'));
    await tester.pumpAndSettle();
    expect(find.text('Yes, there is parking.'), findsOneWidget);
    expect(calls, 2);
  });

  testWidgets('a hotel that is gone says so', (tester) async {
    await pumpDetails(
      tester,
      onLoad: (_, _) async =>
          throw const ApiException('not_found', status: 404),
    );
    expect(find.text('This hotel is no longer listed'), findsOneWidget);
  });

  testWidgets('a failed load can be retried', (tester) async {
    var fail = true;
    await pumpDetails(
      tester,
      onLoad: (_, _) async {
        if (fail) throw const ApiException(ApiException.network);
        return details();
      },
    );
    expect(find.text("We couldn't load this hotel"), findsOneWidget);
    fail = false;
    await tester.tap(find.text('Try again'));
    await tester.pumpAndSettle();
    expect(find.text('1 / 2 · Pool'), findsOneWidget);
  });
}
