import 'package:flutter_test/flutter_test.dart';
import 'package:hotel_booking/app/theme.dart';
import 'package:hotel_booking/core/api/api_exception.dart';
import 'package:hotel_booking/data/models/sign_up_details.dart';
import 'package:hotel_booking/features/auth/screens/sign_up_screen.dart';
import 'package:material_ui/material_ui.dart';

Future<List<SignUpDetails>> pumpSignUp(
  WidgetTester tester, {
  Size size = const Size(393, 852),
  Future<void> Function(SignUpDetails)? onCreateAccount,
}) async {
  tester.view
    ..physicalSize = size
    ..devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  final created = <SignUpDetails>[];
  await tester.pumpWidget(
    MaterialApp(
      theme: AppTheme.light,
      home: SignUpScreen(
        onCreateAccount: onCreateAccount ?? (d) async => created.add(d),
        onLogIn: () {},
        onOpenPolicy: (_) {},
      ),
    ),
  );
  await tester.pumpAndSettle();
  return created;
}

Future<void> fill(
  WidgetTester tester, {
  String name = 'Asha Rao',
  String email = 'asha@example.com',
  String phone = '9876543210',
  String password = 'beach2025',
  String? confirm,
  bool agree = true,
}) async {
  final fields = find.byType(TextFormField);
  await tester.enterText(fields.at(0), name);
  await tester.enterText(fields.at(1), email);
  await tester.enterText(fields.at(2), phone);
  await tester.enterText(fields.at(3), password);
  await tester.enterText(fields.at(4), confirm ?? password);
  if (agree) {
    await tester.ensureVisible(find.byType(Checkbox));
    await tester.tap(find.byType(Checkbox));
  }
  await tester.ensureVisible(find.text('Create Account'));
  await tester.pumpAndSettle();
  await tester.tap(find.text('Create Account'));
  await tester.pumpAndSettle();
}

void main() {
  for (final size in const [Size(320, 640), Size(768, 1024), Size(1440, 900)]) {
    testWidgets('lays out at $size', (tester) async {
      await pumpSignUp(tester, size: size);
      expect(tester.takeException(), isNull);
    });
  }

  testWidgets('valid details are passed on', (tester) async {
    final created = await pumpSignUp(tester);
    await fill(tester, name: ' Asha Rao ');
    expect(created.single.fullName, 'Asha Rao');
    expect(created.single.phone, '9876543210');
    expect(created.single.password, 'beach2025');
  });

  testWidgets('a weak password is rejected', (tester) async {
    final created = await pumpSignUp(tester);
    await fill(tester, password: 'beach');
    expect(
      find.text('Your password needs everything listed below'),
      findsOneWidget,
    );
    expect(created, isEmpty);
  });

  testWidgets('mismatched passwords are rejected', (tester) async {
    final created = await pumpSignUp(tester);
    await fill(tester, confirm: 'beach2026');
    expect(find.text("The passwords don't match"), findsOneWidget);
    expect(created, isEmpty);
  });

  testWidgets('the terms must be accepted', (tester) async {
    final created = await pumpSignUp(tester);
    await fill(tester, agree: false);
    expect(find.text('Agree to the terms to continue'), findsOneWidget);
    expect(created, isEmpty);
  });

  testWidgets('a failure shows an error', (tester) async {
    await pumpSignUp(
      tester,
      onCreateAccount: (_) async => throw Exception('offline'),
    );
    await fill(tester);
    expect(find.textContaining("couldn't create"), findsOneWidget);
  });

  testWidgets('an email already in use marks the email box', (tester) async {
    await pumpSignUp(
      tester,
      onCreateAccount: (_) async =>
          throw const ApiException('email_taken', status: 409, field: 'email'),
    );
    await fill(tester);
    expect(find.text('An account already uses this email'), findsOneWidget);
  });

  testWidgets('without a backend it says so instead of succeeding', (
    tester,
  ) async {
    await pumpSignUp(
      tester,
      onCreateAccount: (_) async =>
          throw const ApiException(ApiException.notConnected),
    );
    await fill(tester);
    expect(find.textContaining("isn't connected yet"), findsOneWidget);
  });
}
