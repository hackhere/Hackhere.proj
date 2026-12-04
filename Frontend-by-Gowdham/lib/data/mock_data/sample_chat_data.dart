import '../../core/constants/app_assets.dart';
import '../models/chat_message.dart';
import '../models/hotel_suggestion.dart';

/// Canned answers for previewing the AI chat page. No AI is involved: replies
/// are picked by looking for keywords in the user's last message.
abstract final class SampleChatData {
  static const suggestedPrompts = [
    'Find hotels near the beach',
    'Hotels under ₹5,000 a night',
    'Family-friendly stays in Bangalore',
    'Somewhere close to Coimbatore Airport',
  ];

  static const _coimbatore = HotelSuggestion(
    id: 'cbe-1',
    name: 'Nilgiri Palm Retreat',
    area: 'Avinashi Road',
    city: 'Coimbatore',
    rating: 4.6,
    pricePerNight: 4800,
    image: AppAssets.hotelCoimbatore,
  );
  static const _chennai = HotelSuggestion(
    id: 'maa-1',
    name: 'Coral House',
    area: 'East Coast Road',
    city: 'Chennai',
    rating: 4.7,
    pricePerNight: 7200,
    image: AppAssets.hotelChennai,
  );
  static const _bangalore = HotelSuggestion(
    id: 'blr-1',
    name: 'Courtyard Terraces',
    area: 'Indiranagar',
    city: 'Bangalore',
    rating: 4.5,
    pricePerNight: 6400,
    image: AppAssets.hotelBangalore,
  );
  static const _goa = HotelSuggestion(
    id: 'goi-1',
    name: 'Palmera Cliff Resort',
    area: 'Vagator',
    city: 'Goa',
    rating: 4.8,
    pricePerNight: 11500,
    image: AppAssets.hotelGoa,
  );

  /// Checked in order; the first reply with a matching keyword wins.
  static const _replies = <(List<String>, ChatMessage)>[
    (
      ['beach', 'sea', 'goa', 'coast'],
      ChatMessage.assistant(
        'These two put you right by the sea. Palmera Cliff has the better '
        'views; Coral House is quieter and costs less.',
        hotels: [_goa, _chennai],
      ),
    ),
    (
      ['budget', 'cheap', 'under', 'affordable'],
      ChatMessage.assistant(
        'Nilgiri Palm Retreat comes in under ₹5,000 a night and still has a '
        'pool and breakfast included.',
        hotels: [_coimbatore],
      ),
    ),
    (
      ['family', 'kids', 'children', 'bangalore', 'bengaluru'],
      ChatMessage.assistant(
        'Both of these have family rooms. Courtyard Terraces is in the middle '
        'of Bangalore, close to parks and places to eat.',
        hotels: [_bangalore, _coimbatore],
      ),
    ),
    (
      ['airport', 'coimbatore', 'flight'],
      ChatMessage.assistant(
        'Avinashi Road is a short drive from Coimbatore Airport, and Nilgiri '
        'Palm Retreat is the closest of these stays.',
        hotels: [_coimbatore],
      ),
    ),
    (
      ['chennai', 'madras'],
      ChatMessage.assistant(
        'Coral House is on the East Coast Road, with beach access and a spa.',
        hotels: [_chennai],
      ),
    ),
    (
      ['hi', 'hello', 'hey'],
      ChatMessage.assistant(
        'Hello! Where would you like to stay, and on what budget?',
      ),
    ),
  ];

  static const _fallback = ChatMessage.assistant(
    "I'm a preview, so I only know a few answers. Try asking about beaches, "
    'a budget, family stays, Bangalore, Chennai or Coimbatore Airport.',
  );

  /// Waits a moment, as a real reply would, then answers the last message.
  static Future<ChatMessage> reply(List<ChatMessage> conversation) async {
    await Future<void>.delayed(const Duration(milliseconds: 1200));
    final words = conversation.last.text
        .toLowerCase()
        .split(RegExp('[^a-z]+'))
        .toSet();
    for (final (keywords, answer) in _replies) {
      if (keywords.any(words.contains)) return answer;
    }
    return _fallback;
  }
}
