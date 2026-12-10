import 'package:material_ui/material_ui.dart';

import '../../core/auth/auth_session.dart';
import '../../data/models/chat_message.dart';
import '../../data/models/saved_chat.dart';
import '../../data/repositories/chat_repository.dart';

/// Where the chat page keeps conversations. Only signed-in users' chats are
/// kept, on their account, so they're there again after logging back in.
abstract interface class ChatHistory {
  /// False for guests: nothing is saved.
  bool get isAvailable;

  /// Notifies when [isAvailable] may have changed (log in, log out).
  Listenable get changes;

  /// Replies to the last message and saves both to the chat [chatId], or to a
  /// new chat when it's null.
  Future<ChatTurn> ask(List<ChatMessage> conversation, {String? chatId});

  Future<List<SavedChatSummary>> list();
  Future<SavedChatThread> open(String id);
  Future<void> delete(String id);
}

/// [ChatHistory] on the backend, for the user in [session].
class AccountChatHistory implements ChatHistory {
  const AccountChatHistory(this.repository, this.session);

  final ChatRepository repository;
  final AuthSession session;

  @override
  bool get isAvailable => repository.api != null && session.isLoggedIn;

  @override
  Listenable get changes => session;

  @override
  Future<ChatTurn> ask(List<ChatMessage> conversation, {String? chatId}) =>
      repository.ask(conversation, chatId: chatId);

  @override
  Future<List<SavedChatSummary>> list() => repository.savedChats();

  @override
  Future<SavedChatThread> open(String id) => repository.openChat(id);

  @override
  Future<void> delete(String id) => repository.deleteChat(id);
}
