import 'chat_message.dart';

/// A chat kept on the user's account, as listed (`GET /v1/me/chats`).
class SavedChatSummary {
  const SavedChatSummary({
    required this.id,
    required this.title,
    required this.updatedAt,
    required this.messageCount,
  });

  final String id;

  /// The first question, shortened.
  final String title;
  final DateTime updatedAt;
  final int messageCount;

  factory SavedChatSummary.fromJson(Map<String, dynamic> json) =>
      SavedChatSummary(
        id: json['id'] as String,
        title: json['title'] as String,
        updatedAt: DateTime.parse(json['updatedAt'] as String).toLocal(),
        messageCount: (json['messageCount'] as num).toInt(),
      );
}

/// A saved chat opened again (`GET /v1/me/chats/{id}`).
class SavedChatThread {
  const SavedChatThread({
    required this.id,
    required this.title,
    required this.messages,
  });

  final String id;
  final String title;

  /// Oldest first, with the hotel cards each reply showed.
  final List<ChatMessage> messages;

  factory SavedChatThread.fromJson(Map<String, dynamic> json) =>
      SavedChatThread(
        id: json['id'] as String,
        title: json['title'] as String,
        messages: [
          for (final message in json['messages'] as List)
            ChatMessage.fromSavedJson(message as Map<String, dynamic>),
        ],
      );
}

/// A reply, and the saved chat it belongs to: null when it isn't saved.
class ChatTurn {
  const ChatTurn(this.reply, this.chatId);

  final ChatMessage reply;
  final String? chatId;
}
