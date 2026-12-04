import 'package:flutter_test/flutter_test.dart';
import 'package:hotel_booking/core/api/api_exception.dart';
import 'package:hotel_booking/core/widgets/app_page_scaffold.dart';
import 'package:hotel_booking/data/models/app_user.dart';
import 'package:hotel_booking/features/settings/screens/settings_screen.dart';
import 'package:material_ui/material_ui.dart';

import 'test_app.dart';

const asha = AppUser(
  id: 'u1',
  fullName: 'Asha Raman',
  email: 'asha@example.com',
  phone: '9876543210',
);

Future<void> pumpSettings(
  WidgetTester tester, {
  AppUser? user,
  ThemeMode mode = ThemeMode.system,
  ValueChanged<ThemeMode>? onTheme,
  Future<void> Function({required String fullName, required String phone})?
  onSave,
  Future<void> Function()? onDelete,
  VoidCallback? onLogIn,
}) async {
  tester.view
    ..physicalSize = const Size(393, 1400)
    ..devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(
    testApp(
      SettingsScreen(
        themeMode: mode,
        onThemeModeChanged: onTheme ?? (_) {},
        user: user,
        onLogIn: onLogIn ?? () {},
        onSignUp: () {},
        onSaveProfile: onSave ?? ({required fullName, required phone}) async {},
        onSendPasswordLink: () async {},
        onLogOut: () {},
        onDeleteAccount: onDelete ?? () async {},
        onOpenPolicy: (_) {},
        navigation: AppNavigation(
          onHome: () {},
          onSearch: () {},
          onAiChat: () {},
          onOpenPage: (_) {},
        ),
      ),
    ),
  );
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('picks a theme', (tester) async {
    ThemeMode? picked;
    await pumpSettings(tester, onTheme: (mode) => picked = mode);
    await tester.tap(find.text('Dark'));
    expect(picked, ThemeMode.dark);
  });

  testWidgets('logged out: offers login instead of account actions', (
    tester,
  ) async {
    var loggedIn = false;
    await pumpSettings(tester, onLogIn: () => loggedIn = true);
    expect(find.text('Delete account'), findsNothing);
    await tester.tap(find.text('Log in'));
    expect(loggedIn, isTrue);
  });

  testWidgets('edit profile shows a taken phone number under the field', (
    tester,
  ) async {
    await pumpSettings(
      tester,
      user: asha,
      onSave: ({required fullName, required phone}) async =>
          throw const ApiException('phone_taken', status: 409),
    );
    await tester.tap(find.text('Edit profile'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Save'));
    await tester.pumpAndSettle();
    expect(
      find.text('An account already uses this phone number'),
      findsOneWidget,
    );
  });

  testWidgets('delete account asks first, then reports success', (
    tester,
  ) async {
    var deleted = false;
    await pumpSettings(
      tester,
      user: asha,
      onDelete: () async => deleted = true,
    );
    await tester.tap(find.text('Delete account'));
    await tester.pumpAndSettle();
    expect(deleted, isFalse);
    await tester.tap(find.widgetWithText(FilledButton, 'Delete account'));
    await tester.pumpAndSettle();
    expect(deleted, isTrue);
    expect(find.text('Your account was deleted.'), findsOneWidget);
  });

  testWidgets('dark theme gives pages the dark palette', (tester) async {
    await tester.pumpWidget(
      testApp(
        Builder(builder: (context) => Text(Theme.of(context).brightness.name)),
        dark: true,
      ),
    );
    expect(find.text('dark'), findsOneWidget);
  });
}
