import '../../core/api/api_client.dart';
import '../../core/api/api_exception.dart';
import '../../core/auth/auth_session.dart';
import '../models/account_identifier.dart';
import '../models/app_user.dart';
import '../models/login_credentials.dart';
import '../models/sign_up_details.dart';

/// Login, create account, password reset and account changes. Without a backend ([api] null)
/// every call fails with [ApiException.notConnected]: nothing pretends to
/// succeed.
class AuthRepository {
  const AuthRepository(this.api, this.session);

  final ApiClient? api;
  final AuthSession session;

  Future<void> login(LoginCredentials credentials) async {
    final json = await _api.post('/v1/auth/login', {
      ...credentials.account.toJson(),
      'password': credentials.password,
    });
    _signIn(json);
  }

  Future<void> signUp(SignUpDetails details) async {
    final json = await _api.post('/v1/auth/signup', {
      'fullName': details.fullName,
      'email': details.email,
      'phone': details.phone,
      'password': details.password,
    });
    _signIn(json);
  }

  Future<void> requestPasswordReset(AccountIdentifier account) =>
      _api.post('/v1/auth/password-reset', account.toJson());

  /// Saves the logged-in user's name and phone number (contract 6b).
  Future<void> updateProfile({
    required String fullName,
    required String phone,
  }) async {
    final json = await _api.patch('/v1/me', {
      'fullName': fullName,
      'phone': phone,
    });
    session.updateUser(
      readJson(() => AppUser.fromJson(json['user'] as Map<String, dynamic>)),
    );
  }

  /// Deletes the account for good, then logs out on this device.
  Future<void> deleteAccount() async {
    await _api.delete('/v1/me');
    session.signOut();
  }

  ApiClient get _api =>
      api ?? (throw const ApiException(ApiException.notConnected));

  void _signIn(Map<String, dynamic> json) {
    final (token, user) = readJson(
      () => (
        json['accessToken'] as String,
        AppUser.fromJson(json['user'] as Map<String, dynamic>),
      ),
    );
    session.signIn(token: token, user: user);
  }
}
