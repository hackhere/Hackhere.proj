/// Who is staying, as typed on the booking page.
class GuestDetails {
  const GuestDetails({
    required this.fullName,
    required this.email,
    required this.phone,
    this.specialRequests = '',
  });

  final String fullName;
  final String email;

  /// The ten digits of an Indian mobile number.
  final String phone;

  /// Passed to the hotel as is. Can be empty.
  final String specialRequests;
}

/// What the booking page sends on to payment: the room, the stay and the
/// guest. It carries no price: the price will come from the server's quote
/// (contract v0.4 draft, section 5).
class BookingRequest {
  const BookingRequest({
    required this.hotelId,
    required this.hotelName,
    required this.roomId,
    required this.roomName,
    this.floor,
    this.roomNumber,
    required this.checkIn,
    required this.checkOut,
    required this.rooms,
    required this.guests,
    required this.guest,
    required this.estimatedTotal,
  });

  final String hotelId;
  final String hotelName;
  final String roomId;
  final String roomName;

  /// Null when the hotel assigns the room (no floor plan to pick from).
  final int? floor;

  /// The room picked on the floor plan. With more than one room, the hotel
  /// assigns the others of the same type.
  final String? roomNumber;
  final DateTime checkIn;
  final DateTime checkOut;
  final int rooms;
  final int guests;
  final GuestDetails guest;

  /// Rupees, for showing only: never sent as the price.
  final int estimatedTotal;

  int get nights => checkOut.difference(checkIn).inDays;
}
