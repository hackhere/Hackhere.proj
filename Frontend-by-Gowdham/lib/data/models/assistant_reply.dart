import 'hotel.dart';

class AssistantReply {
  const AssistantReply({required this.message, this.hotels = const []});

  final String message;
  final List<Hotel> hotels;
}
