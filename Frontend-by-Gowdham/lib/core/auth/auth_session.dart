import 'package:material_ui/material_ui.dart';

import '../../data/models/app_user.dart';

/// Who is logged in. Kept in memory, so closing the app logs the user out
/// until the backend team agrees on token storage and refresh.
class AuthSession extends ChangeNotifier {
  AppUser? _user;
  String? _token;

  AppUser? get user => _user;
  String? get token => _token;
  bool get isLoggedIn => _user != null;

  void signIn({required String token, required AppUser user}) {
    _token = token;
    _user = user;
    notifyListeners();
  }

  /// After the user edited their profile.
  void updateUser(AppUser user) {
    if (_user == null) return;
    _user = user;
    notifyListeners();
  }

  /// Only forgets the session on this device; the API has no logout yet.
  void signOut() {
    _token = null;
    _user = null;
    notifyListeners();
  }
}
