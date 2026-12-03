import '../models/assistant_reply.dart';
import 'hotel_data.dart';

/// Canned answers for the homepage assistant preview. No AI is involved.
abstract final class AssistantData {
  static const greeting =
      'Hello! Tell me where you are going, your budget, or what you want to be near.';

  static const _replies = <String, AssistantReply>{
    'Find hotels near the beach.': AssistantReply(
      message: 'These two put you close to the sea:',
      hotels: [HotelData.goa, HotelData.chennai],
    ),
    'Show luxury hotels under ₹5,000.': AssistantReply(
      message: 'This one has a pool and breakfast, and stays under ₹5,000:',
      hotels: [HotelData.coimbatore],
    ),
    'Find hotels near Coimbatore Airport.': AssistantReply(
      message: 'Avinashi Road is a convenient base for the airport:',
      hotels: [HotelData.coimbatore],
    ),
    'Recommend family-friendly hotels.': AssistantReply(
      message: 'Both of these suit a family trip:',
      hotels: [HotelData.bangalore, HotelData.coimbatore],
    ),
  };

  static List<String> get suggestedPrompts => _replies.keys.toList();

  static AssistantReply replyTo(String prompt) =>
      _replies[prompt] ??
      const AssistantReply(
        message:
            'This preview only answers the suggested questions. The full '
            'assistant will handle requests like yours.',
      );
}
