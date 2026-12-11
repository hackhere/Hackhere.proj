import 'package:flutter_test/flutter_test.dart';
import 'package:hotel_booking/app/theme.dart';
import 'package:hotel_booking/data/models/account_identifier.dart';
import 'package:hotel_booking/features/auth/screens/forgot_password_screen.dart';
import 'package:material_ui/material_ui.dart';

Future<void> pumpForgot(
  WidgetTester tester, {
  required Future<void> Function(AccountIdentifier) onSendReset,
  String initialAccount = '',
  Size size = const Size(393, 852),
}) async {
  tester.view
    ..physicalSize = size
    ..devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(
    MaterialApp(
      theme: AppTheme.light,
      home: ForgotPasswordScreen(
        initialAccount: initialAccount,
        onSendReset: onSendReset,
        onBackToLogin: () {},
      ),
    ),
  );
  await tester.pumpAndSettle();
}

void main() {
  for (final size in const [Size(320, 640), Size(768, 1024), Size(1440, 900)]) {
    testWidgets('lays out at $size', (tester) async {
      await pumpForgot(tester, onSendReset: (_) async {}, size: size);
      expect(tester.takeException(), isNull);
    });
  }

  testWidgets('an empty field is rejected', (tester) async {
    final sent = <AccountIdentifier>[];
    await pumpForgot(tester, onSendReset: (a) async => sent.add(a));
    await tester.tap(find.text('Send Reset Link'));
    await tester.pumpAndSettle();
    expect(find.text('Enter your email or phone number'), findsOneWidget);
    expect(sent, isEmpty);
  });

  testWidgets('a phone number is sent and confirmed', (tester) async {
    final sent = <AccountIdentifier>[];
    await pumpForgot(
      tester,
      initialAccount: '98765 43210',
      onSendReset: (a) async => sent.add(a),
    );
    await tester.tap(find.text('Send Reset Link'));
    await tester.pumpAndSettle();
    expect(sent.single.phone, '9876543210');
    expect(find.text('Check your messages'), findsOneWidget);
    expect(find.textContaining('+91 98765 43210'), findsOneWidget);
  });

  testWidgets('a failure shows an error and stays on the form', (tester) async {
    await pumpForgot(
      tester,
      initialAccount: 'asha@example.com',
      onSendReset: (_) async => throw Exception('offline'),
    );
    await tester.tap(find.text('Send Reset Link'));
    await tester.pumpAndSettle();
    expect(find.textContaining("couldn't send"), findsOneWidget);
    expect(find.text('Send Reset Link'), findsOneWidget);
  });

  testWidgets('a different account can be entered after sending', (
    tester,
  ) async {
    await pumpForgot(
      tester,
      initialAccount: 'asha@example.com',
      onSendReset: (_) async {},
    );
    await tester.tap(find.text('Send Reset Link'));
    await tester.pumpAndSettle();
    expect(find.text('Check your email'), findsOneWidget);
    await tester.ensureVisible(find.text('Use a different email or phone'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Use a different email or phone'));
    await tester.pumpAndSettle();
    expect(find.text('Send Reset Link'), findsOneWidget);
  });
}
