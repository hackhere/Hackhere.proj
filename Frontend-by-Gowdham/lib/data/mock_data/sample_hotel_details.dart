import '../../core/api/api_exception.dart';
import '../models/chat_message.dart';
import '../models/hotel.dart';
import '../models/hotel_details.dart';
import '../models/room_layout.dart';
import 'sample_hotels.dart';

/// Details for the sample hotels, for previewing the details page without a
/// backend. Like the sample hotels, everything here is fictional.
abstract final class SampleHotelDetails {
  /// Roughly the middle of each city, for the map.
  static const _cityCentres = {
    'Coimbatore': (11.0168, 76.9558),
    'Chennai': (13.0827, 80.2707),
    'Bangalore': (12.9716, 77.5946),
    'Goa': (15.2993, 74.1240),
  };

  static Future<HotelDetails> details(String id) async {
    await Future<void>.delayed(const Duration(milliseconds: 300));
    final hotel = _find(id);
    final (latitude, longitude) =
        _cityCentres[hotel.city] ?? (20.5937, 78.9629);
    return HotelDetails(
      hotel: hotel,
      address: '${hotel.area}, ${hotel.city}',
      latitude: latitude,
      longitude: longitude,
      description:
          'A sample listing for previewing this page.\n'
          'Connect the backend to see the real description, rooms and map.',
      photos: [HotelPhoto(image: hotel.image)],
      checkInTime: '14:00',
      checkOutTime: '11:00',
      policies: const ['Government photo ID required at check-in.'],
      rooms: [
        HotelRoom(
          id: '${hotel.id}-standard',
          name: 'Standard Room',
          maxGuests: 2,
          beds: '1 double bed',
          pricePerNight: hotel.pricePerNight,
          refundable: true,
          cancellationPolicy:
              'Free cancellation until 48 hours before check-in.',
          inclusions: const [RoomInclusion.wifi],
        ),
        HotelRoom(
          id: '${hotel.id}-deluxe',
          name: 'Deluxe Room',
          description: 'More space, a sitting area and breakfast for two.',
          maxGuests: 3,
          beds: '1 king bed + 1 sofa bed',
          pricePerNight: (hotel.pricePerNight * 1.4).round(),
          refundable: true,
          cancellationPolicy:
              'Free cancellation until 48 hours before check-in.',
          inclusions: const [RoomInclusion.breakfast, RoomInclusion.wifi],
        ),
        HotelRoom(
          id: '${hotel.id}-suite',
          name: 'Suite',
          description: 'A separate living room, breakfast and late check-out.',
          maxGuests: 4,
          beds: '2 queen beds',
          pricePerNight: hotel.pricePerNight * 2,
          refundable: false,
          cancellationPolicy: 'Non-refundable.',
          inclusions: const [
            RoomInclusion.breakfast,
            RoomInclusion.wifi,
            RoomInclusion.lateCheckout,
            RoomInclusion.minibar,
          ],
        ),
      ],
    );
  }

  static Future<HotelReviews> reviews(String id) async {
    final hotel = _find(id);
    return HotelReviews(
      rating: hotel.rating,
      reviewCount: hotel.reviewCount,
      reviews: const [],
    );
  }

  /// Rooms per sample room type, numbered like the backend: each type
  /// starts on a new floor, eight rooms to a floor.
  static const _units = [8, 4, 2];

  static Future<RoomLayout> layout(String hotelId, String roomId) async {
    final details = await SampleHotelDetails.details(hotelId);
    final floors = <RoomFloor>[];
    var floor = 0;
    RoomFloor? match;
    for (final (index, room) in details.rooms.indexed) {
      final mine = <RoomFloor>[];
      for (var unit = 0; unit < _units[index]; unit++) {
        if (unit % 8 == 0) {
          floor++;
          mine.add(RoomFloor(number: floor, rooms: []));
        }
        mine.last.rooms.add(
          RoomUnit(
            number: '$floor${(unit % 8 + 1).toString().padLeft(2, '0')}',
            available: true,
          ),
        );
      }
      if (room.id == roomId) {
        floors.addAll(mine);
        match = mine.first;
      }
    }
    if (match == null) throw const ApiException('not_found', status: 404);
    return RoomLayout(
      hotelId: hotelId,
      hotelName: details.hotel.name,
      room: details.rooms.firstWhere((room) => room.id == roomId),
      floorCount: floor,
      floors: floors,
    );
  }

  static Future<ChatMessage> answer(String id) async {
    await Future<void>.delayed(const Duration(milliseconds: 600));
    return const ChatMessage.assistant(
      "Sample answer: the hotel assistant isn't connected yet. With the "
      'backend running, it answers from this hotel’s listing.',
    );
  }

  static Hotel _find(String id) {
    for (final hotel in SampleHotels.all) {
      if (hotel.id == id) return hotel;
    }
    throw const ApiException('not_found', status: 404);
  }
}
