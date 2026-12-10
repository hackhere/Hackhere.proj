import 'package:flutter_test/flutter_test.dart';
import 'package:hotel_booking/data/models/chat_message.dart';
import 'package:hotel_booking/data/models/hotel_suggestion.dart';
import 'package:hotel_booking/data/models/saved_chat.dart';
import 'package:hotel_booking/features/ai_chat/chat_history.dart';
import 'package:hotel_booking/features/ai_chat/screens/ai_chat_screen.dart';
import 'package:hotel_booking/features/ai_chat/widgets/chat_history_panel.dart';
import 'package:material_ui/material_ui.dart';

import 'test_app.dart';

/// Chats kept in memory, as the backend would keep them.
class FakeHistory extends ChangeNotifier implements ChatHistory {
  FakeHistory({this.signedIn = true});

  bool signedIn;
  final chats = <String, SavedChatThread>{};
  final asked = <String?>[];
  var _next = 0;

  @override
  bool get isAvailable => signedIn;

  @override
  Listenable get changes => this;

  void logOut() {
    signedIn = false;
    notifyListeners();
  }

  @override
  Future<ChatTurn> ask(List<ChatMessage> conversation, {String? chatId}) async {
    asked.add(chatId);
    final id = chatId ?? 'chat_${_next++}';
    final reply = ChatMessage.assistant('Answer ${asked.length}');
    chats[id] = SavedChatThread(
      id: id,
      title: chats[id]?.title ?? conversation.first.text,
      messages: [...conversation, reply],
    );
    return ChatTurn(reply, id);
  }

  @override
  Future<List<SavedChatSummary>> list() async => [
    for (final chat in chats.values.toList().reversed)
      SavedChatSummary(
        id: chat.id,
        title: chat.title,
        updatedAt: DateTime.now(),
        messageCount: chat.messages.length,
      ),
  ];

  @override
  Future<SavedChatThread> open(String id) async => chats[id]!;

  @override
  Future<void> delete(String id) async => chats.remove(id);
}

const _hotel = HotelSuggestion(
  id: 'htl_palmera_cliff',
  name: 'Palmera Cliff Resort',
  area: 'Vagator',
  city: 'Goa',
  rating: 4.8,
  pricePerNight: 11500,
  image: 'assets/images/hotels/goa.jpg',
);

Future<void> pumpChat(
  WidgetTester tester,
  ChatHistory history, {
  Size size = const Size(393, 852),
  VoidCallback? onLogin,
}) async {
  tester.view
    ..physicalSize = size
    ..devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(
    testApp(
      AiChatScreen(
        onAsk: (_) async => const ChatMessage.assistant('Guest answer'),
        history: history,
        onLogin: onLogin,
        onViewHotel: (_) {},
        onHome: () {},
        onSearch: () {},
        onOpenPage: (_) {},
      ),
    ),
  );
  await tester.pumpAndSettle();
}

Future<void> send(WidgetTester tester, String message) async {
  await tester.enterText(find.byType(TextField), message);
  await tester.tap(find.byTooltip('Send'));
  await tester.pumpAndSettle();
}

Future<void> openPastChats(WidgetTester tester) async {
  await tester.tap(find.byTooltip('Past chats'));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('signed in, a chat is saved and continued by its ID', (
    tester,
  ) async {
    final history = FakeHistory();
    await pumpChat(tester, history);
    await send(tester, 'Beach stays in Goa');
    await send(tester, 'Something cheaper?');
    expect(history.asked, [null, 'chat_0']);
    expect(find.text('Answer 2'), findsOneWidget);
    expect(find.text('Online · chats saved'), findsOneWidget);

    await openPastChats(tester);
    expect(find.text('Beach stays in Goa'), findsWidgets);
    expect(find.textContaining('4 messages'), findsOneWidget);
  });

  testWidgets('a past chat opens with its hotel cards and can be continued', (
    tester,
  ) async {
    final history = FakeHistory()
      ..chats['chat_old'] = const SavedChatThread(
        id: 'chat_old',
        title: 'Weekend in Goa',
        messages: [
          ChatMessage.user('Weekend in Goa'),
          ChatMessage.assistant('Try this one.', hotels: [_hotel]),
        ],
      );
    await pumpChat(tester, history);
    await openPastChats(tester);
    await tester.tap(find.text('Weekend in Goa'));
    await tester.pumpAndSettle();

    expect(find.text('Try this one.'), findsOneWidget);
    expect(find.text('Palmera Cliff Resort'), findsOneWidget);
    await send(tester, 'Is breakfast included?');
    expect(history.asked, ['chat_old']);
  });

  testWidgets('new chat starts a fresh saved chat', (tester) async {
    final history = FakeHistory();
    await pumpChat(tester, history);
    await send(tester, 'Hotels in Chennai');
    await tester.tap(find.byTooltip('New chat'));
    await tester.pumpAndSettle();
    await send(tester, 'Hotels in Goa');
    expect(history.asked, [null, null]);
    expect(history.chats.keys, ['chat_0', 'chat_1']);
  });

  testWidgets('deleting the open chat clears the conversation', (tester) async {
    final history = FakeHistory();
    await pumpChat(tester, history);
    await send(tester, 'Hotels in Chennai');
    await openPastChats(tester);
    await tester.tap(find.byTooltip('Delete chat'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Delete'));
    await tester.pumpAndSettle();

    expect(history.chats, isEmpty);
    expect(find.text('No saved chats yet'), findsOneWidget);
    expect(find.text('Answer 1'), findsNothing);
  });

  testWidgets('guests are asked to log in to keep chats', (tester) async {
    var logins = 0;
    final history = FakeHistory(signedIn: false);
    await pumpChat(tester, history, onLogin: () => logins++);
    await send(tester, 'Hotels in Goa');
    expect(find.text('Guest answer'), findsOneWidget);
    expect(history.asked, isEmpty);

    await openPastChats(tester);
    expect(find.text('Keep your chats'), findsOneWidget);
    await tester.tap(find.text('Log in'));
    await tester.pumpAndSettle();
    expect(logins, 1);
  });

  testWidgets('logging out takes a saved chat off the screen', (tester) async {
    final history = FakeHistory();
    await pumpChat(tester, history);
    await send(tester, 'Hotels in Goa');
    history.logOut();
    await tester.pumpAndSettle();
    expect(find.text('Answer 1'), findsNothing);
    expect(find.text('Online · trip planner'), findsOneWidget);
  });

  testWidgets('wide screens show past chats beside the conversation', (
    tester,
  ) async {
    final history = FakeHistory();
    await pumpChat(tester, history, size: const Size(1440, 900));
    expect(tester.takeException(), isNull);
    expect(find.byTooltip('Past chats'), findsNothing);
    expect(find.text('Past chats'), findsOneWidget);
    await send(tester, 'Hotels in Goa');
    expect(find.text('Hotels in Goa'), findsNWidgets(2)); // bubble and list
  });

  test('saved times read naturally', () {
    final now = DateTime(2026, 12, 9, 18);
    expect(whenSaved(now, now), 'Just now');
    expect(
      whenSaved(now.subtract(const Duration(minutes: 5)), now),
      '5 min ago',
    );
    expect(whenSaved(DateTime(2026, 12, 9, 15), now), '3 h ago');
    expect(whenSaved(DateTime(2026, 12, 8, 22), now), 'Yesterday');
    expect(whenSaved(DateTime(2026, 11, 2), now), '2 Nov');
    expect(whenSaved(DateTime(2025, 11, 2), now), '2 Nov 2025');
  });

  test("saved chats are read from the backend's JSON", () {
    final summary = SavedChatSummary.fromJson({
      'id': 'chat_a0a2e118eb063dc7',
      'title': 'A quiet beach stay in Goa for 2 nights',
      'updatedAt': '2026-12-09T18:11:18Z',
      'messageCount': 2,
    });
    expect(summary.updatedAt, DateTime.utc(2026, 12, 9, 18, 11, 18).toLocal());
    expect(summary.messageCount, 2);

    final thread = SavedChatThread.fromJson({
      'id': 'chat_a0a2e118eb063dc7',
      'title': 'A quiet beach stay in Goa for 2 nights',
      'createdAt': '2026-12-09T18:11:18Z',
      'updatedAt': '2026-12-09T18:11:18Z',
      'messages': [
        {'role': 'user', 'text': 'A quiet beach stay', 'hotels': []},
        {
          'role': 'assistant',
          'text': 'Here are 2 hotels in Goa with beach access.',
          'hotels': [
            {
              'id': 'htl_palmera_cliff',
              'name': 'Palmera Cliff Resort',
              'area': 'Vagator',
              'city': 'Goa',
              'rating': 4.8,
              'pricePerNight': 11500,
              'imageUrl': 'http://127.0.0.1:8000/media/demo/x.png',
            },
          ],
        },
      ],
    });
    expect(thread.messages.first.role, ChatRole.user);
    expect(thread.messages.last.role, ChatRole.assistant);
    expect(thread.messages.last.hotels.single.name, 'Palmera Cliff Resort');
    // Sent back with its card as a hotel ID, to continue the chat.
    expect(thread.messages.last.toJson()['hotelIds'], ['htl_palmera_cliff']);
  });
}
