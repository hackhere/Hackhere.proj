import 'package:flutter_test/flutter_test.dart';
import 'package:hotel_booking/data/models/chat_message.dart';
import 'package:hotel_booking/data/models/hotel.dart';
import 'package:hotel_booking/data/models/hotel_details.dart';
import 'package:hotel_booking/data/models/hotel_search_query.dart';
import 'package:hotel_booking/data/models/tour.dart';
import 'package:hotel_booking/features/select_room/screens/select_room_screen.dart';
import 'package:hotel_booking/features/select_room/widgets/inclusion_bar.dart';
import 'package:hotel_booking/features/select_room/widgets/room_details_panel.dart';
import 'package:material_ui/material_ui.dart';

import 'test_app.dart';

const _hotel = Hotel(
  id: 'htl_palmera_cliff',
  name: 'Palmera Cliff Resort',
  area: 'Vagator',
  city: 'Goa',
  rating: 4.8,
  reviewCount: 2310,
  pricePerNight: 6000,
  amenities: [HotelAmenity.pool],
  image: 'https://example.com/cover.jpg',
);

List<HotelRoom> _rooms({bool withDates = false}) => [
  HotelRoom(
    id: 'rm_garden',
    name: 'Garden Room',
    maxGuests: 2,
    beds: '1 double bed',
    pricePerNight: 6000,
    refundable: true,
    cancellationPolicy: 'Free cancellation until 48 hours before check-in.',
    inclusions: const [RoomInclusion.wifi],
    availability: withDates ? RoomAvailability.available : null,
  ),
  HotelRoom(
    id: 'rm_deluxe',
    name: 'Deluxe Sea View',
    description: 'A balcony over the sea.',
    maxGuests: 2,
    beds: '1 king bed',
    pricePerNight: 11500,
    refundable: true,
    inclusions: const [RoomInclusion.breakfast],
    availability: withDates ? RoomAvailability.available : null,
  ),
  HotelRoom(
    id: 'rm_villa',
    name: 'Pool Villa',
    maxGuests: 4,
    beds: '2 queen beds',
    pricePerNight: 28000,
    refundable: false,
    cancellationPolicy: 'Non-refundable.',
    inclusions: const [
      RoomInclusion.breakfast,
      RoomInclusion.airportPickup,
      RoomInclusion.lateCheckout,
    ],
    availability: withDates ? RoomAvailability.soldOut : null,
  ),
];

const _deluxe360 = TourCard(
  id: 'tour_deluxe',
  kind: TourKind.panorama,
  title: 'Deluxe Sea View',
  posterUrl: 'https://example.com/deluxe-poster.jpg',
  roomId: 'rm_deluxe',
);

HotelDetails _details({
  bool withDates = false,
  bool has360 = false,
  List<HotelRoom>? rooms,
}) => HotelDetails(
  hotel: _hotel,
  address: 'Ozran Beach Road, Vagator, Goa',
  latitude: 15.6,
  longitude: 73.7,
  description: 'Cliffside rooms.',
  photos: const [],
  checkInTime: '15:00',
  checkOutTime: '11:00',
  policies: const [],
  rooms: rooms ?? _rooms(withDates: withDates),
  has360: has360,
);

final _query = HotelSearchQuery(
  destination: 'Goa',
  checkIn: DateTime(2027, 1, 10),
  checkOut: DateTime(2027, 1, 12),
  rooms: 1,
  guests: 2,
);

Future<void> _pump(
  WidgetTester tester, {
  HotelSearchQuery? query,
  Future<HotelDetails> Function(String, HotelSearchQuery?)? onLoad,
  Future<ChatMessage> Function(String, List<ChatMessage>)? onAsk,
  void Function(HotelDetails, HotelRoom, HotelSearchQuery?)? onSelect,
  Future<bool> Function(String)? onCheckAsk,
  Size size = const Size(393, 852),
}) async {
  tester.view
    ..physicalSize = size
    ..devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(
    testApp(
      SelectRoomScreen(
        hotelId: _hotel.id,
        hotelName: _hotel.name,
        query: query,
        onLoad: onLoad ?? (_, q) async => _details(withDates: q != null),
        onAsk:
            onAsk ??
            (_, _) async =>
                const ChatMessage.assistant('The Deluxe and the Villa do.'),
        onSelect: onSelect ?? (_, _, _) {},
        onCheckAsk: onCheckAsk ?? (_) async => true,
        onLoadTours: (_) async => const [_deluxe360],
        onLoadTour: (id) async =>
            HotelTour(card: _deluxe360, fileUrl: 'https://example.com/$id.jpg'),
        viewerBuilder: (_, tour, alt) =>
            Text('panorama ${tour.fileUrl}', semanticsLabel: alt),
      ),
    ),
  );
  await tester.pumpAndSettle();
}

Finder _inBar(String label) =>
    find.descendant(of: find.byType(InclusionBar), matching: find.text(label));

Finder _inPanel(String text) => find.descendant(
  of: find.byType(RoomDetailsPanel),
  matching: find.text(text),
);

Future<void> _tap(WidgetTester tester, Finder finder) async {
  await tester.ensureVisible(finder);
  await tester.pumpAndSettle();
  await tester.tap(finder);
  await tester.pumpAndSettle();
}

Future<void> _scrollTo(WidgetTester tester, Finder finder) async {
  await tester.scrollUntilVisible(
    finder,
    300,
    scrollable: find.byType(Scrollable).first,
  );
  await tester.pumpAndSettle();
}

void main() {
  for (final size in const [Size(320, 640), Size(393, 852), Size(1440, 900)]) {
    testWidgets('lays out every part at $size', (tester) async {
      await _pump(tester, query: _query, size: size);
      expect(tester.takeException(), isNull);
      expect(find.text('Choose a room'), findsOneWidget);
      expect(find.text('Room 1 of 3'), findsOneWidget);
      for (final finder in [
        _inPanel('Cancellation'),
        find.text('Ask about the rooms'),
      ]) {
        await _scrollTo(tester, finder);
        expect(tester.takeException(), isNull);
      }
    });
  }

  testWidgets('offers the inclusions the rooms have, then the filters', (
    tester,
  ) async {
    await _pump(tester);
    for (final label in [
      'Breakfast included',
      'Free Wi-Fi',
      'Airport pickup',
      'Late check-out',
      'Free cancellation',
      'Filters',
    ]) {
      expect(_inBar(label), findsOneWidget, reason: label);
    }
    expect(_inBar('Free parking'), findsNothing);
    expect(_inBar('Free minibar'), findsNothing);
  });

  testWidgets('an inclusion button keeps only rooms that include it', (
    tester,
  ) async {
    await _pump(tester);
    await _tap(tester, _inBar('Breakfast included'));
    expect(find.text('2 of 3 room types match.'), findsOneWidget);
    expect(find.text('Room 1 of 2'), findsOneWidget);
    expect(_inPanel('Deluxe Sea View'), findsOneWidget);

    await _tap(tester, _inBar('Free cancellation'));
    expect(find.text('1 of 3 room types match.'), findsOneWidget);
    expect(_inPanel('Deluxe Sea View'), findsOneWidget);
  });

  testWidgets('no match offers to clear the filters', (tester) async {
    await _pump(tester);
    await _tap(tester, _inBar('Late check-out'));
    await _tap(tester, _inBar('Free cancellation'));
    expect(find.text('No rooms match these filters'), findsOneWidget);
    expect(find.byType(RoomDetailsPanel), findsNothing);

    await _tap(tester, find.text('Clear filters'));
    expect(find.text('Room 1 of 3'), findsOneWidget);
  });

  testWidgets('the arrows and a swipe move to the next room type', (
    tester,
  ) async {
    await _pump(tester);
    expect(_inPanel('Garden Room'), findsOneWidget);

    await _tap(tester, find.byTooltip('Next room'));
    expect(find.text('Room 2 of 3'), findsOneWidget);
    expect(_inPanel('Deluxe Sea View'), findsOneWidget);

    await tester.ensureVisible(find.byType(PageView));
    await tester.pumpAndSettle();
    await tester.fling(find.byType(PageView), const Offset(-250, 0), 800);
    await tester.pumpAndSettle();
    expect(find.text('Room 3 of 3'), findsOneWidget);
    expect(_inPanel('Pool Villa'), findsOneWidget);

    await _tap(tester, find.byTooltip('Previous room'));
    expect(find.text('Room 2 of 3'), findsOneWidget);
  });

  testWidgets('shows a 360° view only for a room with a panorama tour', (
    tester,
  ) async {
    await _pump(
      tester,
      onLoad: (_, q) async => _details(withDates: q != null, has360: true),
    );
    expect(find.text('360° view'), findsNothing);

    await _tap(tester, find.byTooltip('Next room'));
    expect(find.text('360° view'), findsOneWidget);
    expect(
      find.text('panorama https://example.com/tour_deluxe.jpg'),
      findsOneWidget,
    );
    expect(
      find.bySemanticsLabel('360° photo: Deluxe Sea View'),
      findsOneWidget,
    );
  });

  testWidgets('without has360 there is no 360° view', (tester) async {
    await _pump(tester);
    await _tap(tester, find.byTooltip('Next room'));
    expect(find.text('360° view'), findsNothing);
  });

  testWidgets('rooms without inclusions get no inclusion buttons', (
    tester,
  ) async {
    await _pump(
      tester,
      onLoad: (_, _) async => _details(
        rooms: [
          for (final room in _rooms())
            HotelRoom(
              id: room.id,
              name: room.name,
              maxGuests: room.maxGuests,
              beds: room.beds,
              pricePerNight: room.pricePerNight,
              refundable: room.refundable,
            ),
        ],
      ),
    );
    expect(_inBar('Breakfast included'), findsNothing);
    expect(_inBar('Free cancellation'), findsOneWidget);
    expect(_inBar('Filters'), findsOneWidget);
    expect(_inPanel("What's included"), findsNothing);
  });

  testWidgets('the assistant is hidden while the backend lacks it', (
    tester,
  ) async {
    await _pump(tester, onCheckAsk: (_) async => false);
    await _scrollTo(tester, _inPanel('Cancellation'));
    await tester.pumpAndSettle();
    expect(find.text('Ask about the rooms'), findsNothing);
  });

  testWidgets('the filter sheet sorts and limits the rooms', (tester) async {
    await _pump(tester);
    await _tap(tester, _inBar('Filters'));
    await _tap(tester, find.text('Price: high to low'));
    await _tap(tester, find.text('4 guests'));
    await _tap(tester, find.text('Show rooms'));

    expect(_inBar('Filters (2)'), findsOneWidget);
    expect(find.text('1 of 3 room types match.'), findsOneWidget);
    expect(_inPanel('Pool Villa'), findsOneWidget);
  });

  testWidgets('a sold-out room cannot be selected', (tester) async {
    HotelRoom? chosen;
    await _pump(tester, query: _query, onSelect: (_, room, _) => chosen = room);
    await _tap(tester, find.byTooltip('Next room'));
    await _tap(tester, find.byTooltip('Next room'));
    final soldOut = find.text('Sold out for your dates');
    await _scrollTo(tester, soldOut);
    await tester.tap(soldOut);
    await tester.pumpAndSettle();
    expect(chosen, isNull);
  });

  testWidgets('selecting a room passes it and the dates on', (tester) async {
    HotelRoom? chosen;
    HotelSearchQuery? dates;
    await _pump(
      tester,
      query: _query,
      onSelect: (_, room, query) {
        chosen = room;
        dates = query;
      },
    );
    await _tap(tester, find.byTooltip('Next room'));
    final select = find.text('Select this room');
    await _scrollTo(tester, select);
    await tester.tap(select);
    expect(chosen?.id, 'rm_deluxe');
    expect(dates, same(_query));
    expect(find.text('per night for your dates, one room'), findsOneWidget);
  });

  testWidgets('loads the rooms for the dates it was given', (tester) async {
    HotelSearchQuery? asked;
    await _pump(
      tester,
      query: _query,
      onLoad: (_, query) async {
        asked = query;
        return _details(withDates: true);
      },
    );
    expect(asked, same(_query));
  });

  testWidgets('the assistant at the end answers questions about rooms', (
    tester,
  ) async {
    List<ChatMessage>? sent;
    await _pump(
      tester,
      onAsk: (_, messages) async {
        sent = List.of(messages);
        return const ChatMessage.assistant('The Deluxe and the Villa do.');
      },
    );
    final suggestion = find.text('Which rooms include breakfast?');
    await _scrollTo(tester, suggestion);
    await tester.tap(suggestion);
    await tester.pumpAndSettle();
    expect(sent?.single.text, 'Which rooms include breakfast?');
    expect(find.text('The Deluxe and the Villa do.'), findsOneWidget);
  });

  testWidgets('a hotel without rooms says so', (tester) async {
    await _pump(tester, onLoad: (_, _) async => _details(rooms: const []));
    expect(find.text('No rooms listed'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });
}
