import 'package:flutter_test/flutter_test.dart';
import 'package:hotel_booking/core/constants/app_strings.dart';
import 'package:hotel_booking/data/mock_data/sample_chat_data.dart';
import 'package:hotel_booking/data/models/chat_message.dart';
import 'package:hotel_booking/features/ai_chat/screens/ai_chat_screen.dart';
import 'package:material_ui/material_ui.dart';

import 'test_app.dart';

Future<void> pumpChat(
  WidgetTester tester,
  Future<ChatMessage> Function(List<ChatMessage>) onAsk, {
  Size size = const Size(393, 852),
}) async {
  tester.view
    ..physicalSize = size
    ..devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(
    testApp(
      AiChatScreen(
        onAsk: onAsk,
        onViewHotel: (_) {},
        onHome: () {},
        onSearch: () {},
        onOpenPage: (_) {},
        suggestedPrompts: SampleChatData.suggestedPrompts,
      ),
    ),
  );
  await tester.pumpAndSettle();
}

Future<void> send(WidgetTester tester, String message) async {
  await tester.enterText(find.byType(TextField), message);
  await tester.tap(find.byTooltip('Send'));
  await tester.pump();
}

void main() {
  for (final size in const [Size(320, 640), Size(1440, 900)]) {
    testWidgets('lays out at $size', (tester) async {
      await pumpChat(tester, SampleChatData.reply, size: size);
      expect(tester.takeException(), isNull);
      expect(find.text(AppStrings.chatGreeting), findsOneWidget);
    });
  }

  testWidgets('a typed message gets an answer with hotels', (tester) async {
    List<ChatMessage>? asked;
    await pumpChat(tester, (conversation) {
      asked = conversation;
      return SampleChatData.reply(conversation);
    });
    await send(tester, 'Something near the beach');
    expect(find.text('Something near the beach'), findsOneWidget);
    expect(find.text('Typing…'), findsOneWidget);
    await tester.pump(const Duration(seconds: 2));
    await tester.pumpAndSettle();
    expect(asked!.last.text, 'Something near the beach');
    expect(find.text('Palmera Cliff Resort'), findsOneWidget);
  });

  testWidgets('a suggested prompt is sent when tapped', (tester) async {
    await pumpChat(tester, SampleChatData.reply);
    await tester.ensureVisible(
      find.text(SampleChatData.suggestedPrompts.first),
    );
    await tester.pumpAndSettle();
    await tester.tap(find.text(SampleChatData.suggestedPrompts.first));
    await tester.pump(const Duration(seconds: 2));
    await tester.pumpAndSettle();
    expect(find.text(SampleChatData.suggestedPrompts.first), findsOneWidget);
    expect(find.text(AppStrings.chatGreeting), findsNothing);
  });

  testWidgets('a failure can be retried', (tester) async {
    var calls = 0;
    await pumpChat(tester, (_) async {
      calls++;
      if (calls == 1) throw Exception('offline');
      return const ChatMessage.assistant('Back online');
    });
    await send(tester, 'hello');
    await tester.pumpAndSettle();
    expect(find.text(AppStrings.chatFailed), findsOneWidget);
    await tester.tap(find.text('Try again'));
    await tester.pumpAndSettle();
    expect(find.text('Back online'), findsOneWidget);
  });

  testWidgets('new chat clears the conversation', (tester) async {
    await pumpChat(tester, (_) async => const ChatMessage.assistant('Hi'));
    await send(tester, 'hello');
    await tester.pumpAndSettle();
    await tester.tap(find.byTooltip('New chat'));
    await tester.pumpAndSettle();
    expect(find.text(AppStrings.chatGreeting), findsOneWidget);
  });

  testWidgets('the bottom bar opens Search', (tester) async {
    var searches = 0;
    tester.view
      ..physicalSize = const Size(393, 852)
      ..devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(
      testApp(
        AiChatScreen(
          onAsk: SampleChatData.reply,
          onViewHotel: (_) {},
          onHome: () {},
          onSearch: () => searches++,
          onOpenPage: (_) {},
        ),
      ),
    );
    expect(find.byTooltip('Back'), findsNothing);
    await tester.tap(find.text('Search'));
    expect(searches, 1);
  });
}
