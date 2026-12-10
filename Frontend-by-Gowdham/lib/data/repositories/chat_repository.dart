import '../../core/api/api_client.dart';
import '../mock_data/sample_chat_data.dart';
import '../models/chat_message.dart';
import '../models/saved_chat.dart';

/// The AI chat. Without a backend ([api] null) it answers from sample replies,
/// and the page says so.
class ChatRepository {
  const ChatRepository(this.api);

  final ApiClient? api;

  Future<ChatMessage> reply(List<ChatMessage> conversation) async =>
      (await ask(conversation)).reply;

  /// Replies to the last message. Signed in, the backend saves the chat:
  /// pass the returned [ChatTurn.chatId] with the next message to continue it.
  Future<ChatTurn> ask(List<ChatMessage> conversation, {String? chatId}) async {
    final api = this.api;
    if (api == null) {
      return ChatTurn(await SampleChatData.reply(conversation), null);
    }
    final json = await api.post('/v1/chat', {
      'messages': [for (final message in conversation) message.toJson()],
      'chatId': ?chatId,
    });
    return readJson(
      () => ChatTurn(
        ChatMessage.fromJson(json['reply'] as Map<String, dynamic>),
        json['chatId'] as String?,
      ),
    );
  }

  /// The signed-in user's saved chats, newest first.
  Future<List<SavedChatSummary>> savedChats() async {
    final api = this.api;
    if (api == null) return const [];
    final json = await api.get('/v1/me/chats');
    return readJson(
      () => [
        for (final chat in json['chats'] as List)
          SavedChatSummary.fromJson(chat as Map<String, dynamic>),
      ],
    );
  }

  Future<SavedChatThread> openChat(String id) async {
    final json = await api!.get('/v1/me/chats/${Uri.encodeComponent(id)}');
    return readJson(() => SavedChatThread.fromJson(json));
  }

  Future<void> deleteChat(String id) async {
    await api!.delete('/v1/me/chats/${Uri.encodeComponent(id)}');
  }
}
