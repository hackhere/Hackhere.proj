import 'package:flutter_test/flutter_test.dart';
import 'package:hotel_booking/core/api/api_exception.dart';
import 'package:hotel_booking/data/mock_data/sample_hotel_details.dart';
import 'package:hotel_booking/data/models/hotel_details.dart';
import 'package:hotel_booking/data/models/hotel_search_query.dart';
import 'package:hotel_booking/data/models/room_layout.dart';
import 'package:hotel_booking/data/models/tour.dart';
import 'package:hotel_booking/features/pick_room/screens/pick_room_screen.dart';
import 'package:material_ui/material_ui.dart';

import 'test_app.dart';

const _room = HotelRoom(
  id: 'rm_std',
  name: 'Standard Room',
  maxGuests: 2,
  beds: '1 queen bed',
  pricePerNight: 5200,
  refundable: true,
);

const _outside = TourCard(
  id: 'tour_outside',
  kind: TourKind.model,
  title: 'The building',
  posterUrl: 'https://x/outside.png',
);
const _inside = TourCard(
  id: 'tour_inside',
  kind: TourKind.panorama,
  title: 'Standard Room',
  posterUrl: 'https://x/inside.png',
  roomId: 'rm_std',
);

RoomLayout _layout({bool free = true}) => RoomLayout(
  hotelId: 'htl_marina',
  hotelName: 'Marina Lights Hotel',
  room: _room,
  floorCount: 3,
  floors: [
    RoomFloor(
      number: 1,
      rooms: [
        for (var i = 1; i <= 8; i++) RoomUnit(number: '10$i', available: free),
      ],
    ),
    RoomFloor(
      number: 2,
      rooms: [
        for (var i = 1; i <= 3; i++) RoomUnit(number: '20$i', available: free),
      ],
    ),
  ],
);

Future<RoomLayout> _unsupported(
  String _,
  String _,
  HotelSearchQuery? _,
) async => throw const ApiException(ApiException.notSupported, status: 404);

final _query = HotelSearchQuery(
  destination: 'Chennai',
  checkIn: DateTime(2027, 1, 10),
  checkOut: DateTime(2027, 1, 12),
  rooms: 1,
  guests: 2,
);

Future<void> _pump(
  WidgetTester tester, {
  Future<RoomLayout> Function(String, String, HotelSearchQuery?)? onLoadLayout,
  List<TourCard> tours = const [_outside, _inside],
  bool hasTours = true,
  void Function(HotelRoom, RoomPick)? onContinue,
  VoidCallback? onSkip,
  HotelSearchQuery? query,
  Size size = const Size(393, 852),
  bool settle = true,
}) async {
  tester.view
    ..physicalSize = size
    ..devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(
    testApp(
      PickRoomScreen(
        hotelId: 'htl_marina',
        hotelName: 'Marina Lights Hotel',
        room: _room,
        hasTours: hasTours,
        query: query,
        onLoadLayout: onLoadLayout ?? (_, _, _) async => _layout(),
        onLoadTours: (_) async => tours,
        onLoadTour: (id) async => HotelTour(
          card: id == _outside.id ? _outside : _inside,
          fileUrl: 'https://x/$id.file',
        ),
        onContinue: onContinue ?? (_, _) {},
        onSkip: onSkip ?? () {},
        viewerBuilder: (_, tour, alt) =>
            Text('viewer ${tour.fileUrl}', semanticsLabel: alt),
      ),
    ),
  );
  if (settle) {
    await tester.pumpAndSettle();
  } else {
    // The page shows a spinner until it's replaced, so it never settles.
    await tester.pump();
    await tester.pump();
  }
}

Future<void> _tap(WidgetTester tester, Finder finder) async {
  await tester.ensureVisible(finder);
  await tester.pumpAndSettle();
  await tester.tap(finder);
  await tester.pumpAndSettle();
}

Finder _door(String number) => find.bySemanticsLabel(RegExp('^Room $number,'));
Finder _floor(int number) => find.bySemanticsLabel(RegExp('^Floor $number, '));

void main() {
  for (final size in const [Size(320, 640), Size(393, 852), Size(1440, 900)]) {
    testWidgets('lays out at $size', (tester) async {
      await _pump(tester, query: _query, size: size);
      expect(tester.takeException(), isNull);
      await tester.scrollUntilVisible(
        find.text('Pick a room'),
        300,
        scrollable: find.byType(Scrollable).first,
      );
      expect(tester.takeException(), isNull);
    });
  }

  testWidgets('shows the hotel outside and the room inside from tours', (
    tester,
  ) async {
    await _pump(tester);
    expect(find.text('viewer https://x/tour_outside.file'), findsOneWidget);

    await _tap(tester, find.text('Interior'));
    expect(find.text('viewer https://x/tour_inside.file'), findsOneWidget);
    expect(find.text('Drag to look around.'), findsOneWidget);
  });

  testWidgets('with one view there is no switch', (tester) async {
    await _pump(tester, tours: const [_inside]);
    expect(find.text('Exterior'), findsNothing);
    expect(find.text('Inside the Standard Room'), findsOneWidget);
    expect(find.text('viewer https://x/tour_inside.file'), findsOneWidget);
  });

  testWidgets('without tours there is no look-around section', (tester) async {
    // hasTours false: the tours aren't fetched, even though some exist.
    await _pump(tester, hasTours: false, tours: const [_outside]);
    expect(find.text('Look around'), findsNothing);
    expect(find.text('viewer https://x/tour_outside.file'), findsNothing);
    expect(_door('101'), findsOneWidget);
  });

  testWidgets('highlights only the floors with this room type', (tester) async {
    await _pump(tester);
    expect(
      find.text(
        'Floors 1 and 2 have this room type, out of 3 floors. '
        'Tap a floor, then a room.',
      ),
      findsOneWidget,
    );
    expect(find.bySemanticsLabel('Floor 3, none of this room'), findsOneWidget);
    expect(find.text('Lobby'), findsOneWidget);
    expect(_door('101'), findsOneWidget);
    expect(_door('201'), findsNothing);
  });

  testWidgets('picking a room and continuing passes it on', (tester) async {
    RoomPick? pick;
    await _pump(tester, query: _query, onContinue: (_, p) => pick = p);
    await _tap(tester, _floor(2));
    await _tap(tester, _door('202'));
    expect(find.text('Room 202 · Floor 2'), findsOneWidget);

    await _tap(tester, find.text('Continue with 202'));
    expect(pick, (floor: 2, roomNumber: '202'));
  });

  testWidgets('when the type is sold out no room can be picked', (
    tester,
  ) async {
    var continued = false;
    await _pump(
      tester,
      query: _query,
      onLoadLayout: (_, _, _) async => _layout(free: false),
      onContinue: (_, _) => continued = true,
    );
    expect(
      find.textContaining('No Standard Room rooms are free'),
      findsOneWidget,
    );
    await _tap(tester, _door('101'));
    await _tap(tester, find.text('Pick a room'));
    expect(continued, isFalse);
  });

  testWidgets('without floor plans the hotel assigns the room', (tester) async {
    RoomPick? pick;
    HotelRoom? room;
    await _pump(
      tester,
      onLoadLayout: _unsupported,
      onContinue: (r, p) {
        room = r;
        pick = p;
      },
    );
    expect(find.text('Floors with this room'), findsNothing);
    expect(find.text('The hotel assigns your room'), findsOneWidget);
    expect(find.text('viewer https://x/tour_outside.file'), findsOneWidget);

    await _tap(tester, find.text('Continue to booking'));
    expect(room?.id, 'rm_std');
    expect(pick, (floor: null, roomNumber: null));
  });

  testWidgets('with nothing to show it skips to booking', (tester) async {
    var skipped = 0;
    await _pump(
      tester,
      onLoadLayout: _unsupported,
      hasTours: false,
      onSkip: () => skipped++,
      settle: false,
    );
    expect(skipped, 1);
    expect(find.text('Look around'), findsNothing);
  });

  testWidgets('a room type that is gone says so', (tester) async {
    await _pump(
      tester,
      onLoadLayout: (_, _, _) async =>
          throw const ApiException('not_found', status: 404),
    );
    expect(find.text('This room type is no longer offered'), findsOneWidget);
  });

  test('sample data numbers rooms like the backend', () async {
    final details = await SampleHotelDetails.details('maa-1');
    final ids = [for (final room in details.rooms) room.id];
    final first = await SampleHotelDetails.layout(details.hotel.id, ids[0]);
    final second = await SampleHotelDetails.layout(details.hotel.id, ids[1]);
    expect(first.floors.single.rooms.first.number, '101');
    expect(first.floors.single.rooms, hasLength(8));
    expect(second.floors.single.number, 2);
    expect(second.floors.single.rooms.map((r) => r.number), [
      '201',
      '202',
      '203',
      '204',
    ]);
    expect(first.floorCount, 3);
  });
}
