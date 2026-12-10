import 'hotel_suggestion.dart';

enum ChatRole { user, assistant }

/// One message in the AI chat.
class ChatMessage {
  const ChatMessage.user(this.text) : role = ChatRole.user, hotels = const [];

  const ChatMessage.assistant(this.text, {this.hotels = const []})
    : role = ChatRole.assistant;

  final ChatRole role;
  final String text;

  /// Hotels shown as cards under an assistant message.
  final List<HotelSuggestion> hotels;

  /// As sent to `POST /v1/chat` (API_CONTRACT.md, 6).
  Map<String, dynamic> toJson() => {
    'role': role.name,
    'text': text,
    if (hotels.isNotEmpty) 'hotelIds': [for (final hotel in hotels) hotel.id],
  };

  /// Reads a message of a saved chat (API contract v0.5, 6.5).
  factory ChatMessage.fromSavedJson(Map<String, dynamic> json) =>
      json['role'] == 'user'
      ? ChatMessage.user(json['text'] as String)
      : ChatMessage.fromJson(json);

  /// Reads the assistant's reply.
  factory ChatMessage.fromJson(Map<String, dynamic> json) =>
      ChatMessage.assistant(
        json['text'] as String,
        hotels: [
          for (final hotel in json['hotels'] as List? ?? const [])
            HotelSuggestion.fromJson(hotel as Map<String, dynamic>),
        ],
      );
}
