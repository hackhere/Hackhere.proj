import 'package:flutter_test/flutter_test.dart';
import 'package:hotel_booking/app/theme.dart';
import 'package:hotel_booking/core/api/api_exception.dart';
import 'package:hotel_booking/data/models/login_credentials.dart';
import 'package:hotel_booking/features/auth/screens/login_screen.dart';
import 'package:material_ui/material_ui.dart';

Future<List<LoginCredentials>> pumpLogin(
  WidgetTester tester, {
  Size size = const Size(393, 852),
  Object? error,
}) async {
  tester.view
    ..physicalSize = size
    ..devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  final submitted = <LoginCredentials>[];
  await tester.pumpWidget(
    MaterialApp(
      theme: AppTheme.light,
      home: LoginScreen(
        onLogin: (credentials) async {
          submitted.add(credentials);
          if (error != null) throw error;
        },
        onForgotPassword: (_) {},
        onSignUp: () {},
      ),
    ),
  );
  await tester.pumpAndSettle();
  return submitted;
}

Future<void> logIn(WidgetTester tester, String account, String password) async {
  await tester.enterText(find.byType(TextFormField).first, account);
  await tester.enterText(find.byType(TextFormField).last, password);
  await tester.tap(find.text('Log In'));
  await tester.pumpAndSettle();
}

void main() {
  for (final size in const [
    Size(320, 640),
    Size(393, 852),
    Size(852, 393),
    Size(768, 1024),
    Size(1440, 900),
  ]) {
    testWidgets('lays out at $size', (tester) async {
      await pumpLogin(tester, size: size);
      expect(tester.takeException(), isNull);
      expect(find.text('Log In'), findsOneWidget);
    });
  }

  testWidgets('empty fields show errors and nothing is submitted', (
    tester,
  ) async {
    final submitted = await pumpLogin(tester);
    await logIn(tester, '', '');
    expect(find.text('Enter your email or phone number'), findsOneWidget);
    expect(find.text('Enter your password'), findsOneWidget);
    expect(submitted, isEmpty);
  });

  testWidgets('an email is passed on, trimmed', (tester) async {
    final submitted = await pumpLogin(tester);
    await logIn(tester, ' asha@example.com ', 'secret');
    expect(submitted.single.account.email, 'asha@example.com');
    expect(submitted.single.account.phone, isNull);
    expect(submitted.single.password, 'secret');
  });

  for (final typed in const [
    '9876543210',
    '98765 43210',
    '+91 98765-43210',
    '098765 43210',
  ]) {
    testWidgets('"$typed" is read as a phone number', (tester) async {
      final submitted = await pumpLogin(tester);
      await logIn(tester, typed, 'secret');
      expect(submitted.single.account.phone, '9876543210');
      expect(submitted.single.account.email, isNull);
    });
  }

  testWidgets('a malformed email is rejected', (tester) async {
    final submitted = await pumpLogin(tester);
    await logIn(tester, 'asha@mail', 'secret');
    expect(find.text('Enter a valid email address'), findsOneWidget);
    expect(submitted, isEmpty);
  });

  testWidgets('a short phone number is rejected', (tester) async {
    final submitted = await pumpLogin(tester);
    await logIn(tester, '98765', 'secret');
    expect(find.text('Enter a valid 10-digit mobile number'), findsOneWidget);
    expect(submitted, isEmpty);
  });

  testWidgets('the password can be shown', (tester) async {
    await pumpLogin(tester);
    await tester.tap(find.byTooltip('Show password'));
    await tester.pump();
    expect(find.byTooltip('Hide password'), findsOneWidget);
  });

  testWidgets('wrong details show a message and keep what was typed', (
    tester,
  ) async {
    await pumpLogin(
      tester,
      error: const ApiException('invalid_credentials', status: 401),
    );
    await logIn(tester, 'asha@example.com', 'secret');
    expect(find.text('Wrong email, phone number or password.'), findsOneWidget);
    expect(find.text('asha@example.com'), findsOneWidget);
  });

  testWidgets('without a backend it says so instead of logging in', (
    tester,
  ) async {
    await pumpLogin(
      tester,
      error: const ApiException(ApiException.notConnected),
    );
    await logIn(tester, 'asha@example.com', 'secret');
    expect(find.textContaining("isn't connected yet"), findsOneWidget);
  });
}
