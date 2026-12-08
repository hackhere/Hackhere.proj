import 'hotel_details.dart';

/// One room, as numbered on its door.
class RoomUnit {
  const RoomUnit({required this.number, required this.available});

  final String number;

  /// False when its room type is sold out or too small for the dates.
  final bool available;

  factory RoomUnit.fromJson(Map<String, dynamic> json) => RoomUnit(
    number: json['number'] as String,
    available: json['available'] as bool,
  );
}

/// A floor with rooms of the chosen type. 1 is the first floor above the
/// lobby.
class RoomFloor {
  const RoomFloor({required this.number, required this.rooms});

  final int number;
  final List<RoomUnit> rooms;

  bool get hasFreeRoom => rooms.any((room) => room.available);

  factory RoomFloor.fromJson(Map<String, dynamic> json) => RoomFloor(
    number: json['number'] as int,
    rooms: [
      for (final room in json['rooms'] as List)
        RoomUnit.fromJson(room as Map<String, dynamic>),
    ],
  );
}

/// Where one room type's rooms are in the hotel. Not in contract v0.5: the
/// pick-room page hides the floor plan while the backend doesn't offer it.
class RoomLayout {
  const RoomLayout({
    required this.hotelId,
    required this.hotelName,
    required this.room,
    required this.floorCount,
    required this.floors,
  });

  final String hotelId;
  final String hotelName;

  /// The room type, priced as on the room page.
  final HotelRoom room;

  /// Floors with rooms in the building, not counting the lobby.
  final int floorCount;

  /// Only floors with this room type, lowest first.
  final List<RoomFloor> floors;

  factory RoomLayout.fromJson(Map<String, dynamic> json) {
    return RoomLayout(
      hotelId: json['hotelId'] as String,
      hotelName: json['hotelName'] as String,
      room: HotelRoom.fromJson(json['room'] as Map<String, dynamic>),
      floorCount: json['floorCount'] as int,
      floors: [
        for (final floor in json['floors'] as List)
          RoomFloor.fromJson(floor as Map<String, dynamic>),
      ],
    );
  }
}
