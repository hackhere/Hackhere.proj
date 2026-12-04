import 'app/app.dart';
import 'app/routes.dart';

/// Opens the app on the login page (the homepage is underneath):
///
///     flutter run -t lib/main_login.dart
void main() => startApp(initialRoute: AppRoutes.login);
