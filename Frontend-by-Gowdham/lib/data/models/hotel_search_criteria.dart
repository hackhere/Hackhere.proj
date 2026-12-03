import '../../core/utils/formatters.dart';

class HotelSearchCriteria {
  const HotelSearchCriteria({
    required this.destination,
    required this.checkIn,
    required this.checkOut,
    required this.rooms,
    required this.guests,
    this.preferredLocation,
  });

  final String destination;
  final DateTime checkIn;
  final DateTime checkOut;
  final int rooms;
  final int guests;

  /// What the user typed about where they want to stay; null when left empty.
  final String? preferredLocation;

  String get summary => [
    destination,
    '${Formatters.date(checkIn)} to ${Formatters.date(checkOut)}',
    Formatters.count(rooms, 'room'),
    Formatters.count(guests, 'guest'),
    if (preferredLocation != null) 'Preferred location: $preferredLocation',
  ].join(' · ');
}
