import '../../core/api/api_client.dart';
import '../mock_data/sample_chat_data.dart';
import '../models/chat_message.dart';

/// The AI chat. Without a backend ([api] null) it answers from sample replies,
/// and the page says so.
class ChatRepository {
  const ChatRepository(this.api);

  final ApiClient? api;

  Future<ChatMessage> reply(List<ChatMessage> conversation) async {
    final api = this.api;
    if (api == null) return SampleChatData.reply(conversation);
    final json = await api.post('/v1/chat', {
      'messages': [for (final message in conversation) message.toJson()],
    });
    return readJson(
      () => ChatMessage.fromJson(json['reply'] as Map<String, dynamic>),
    );
  }
}
