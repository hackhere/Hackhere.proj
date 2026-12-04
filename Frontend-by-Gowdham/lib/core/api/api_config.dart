/// Where the backend is. Set when building, never in code:
///
///     flutter run --dart-define=API_BASE_URL=https://api.example.com
///
/// Left empty, the app runs without a backend: see the repositories in
/// `lib/data/repositories/`.
abstract final class ApiConfig {
  static const baseUrl = String.fromEnvironment('API_BASE_URL');
  static bool get isConfigured => baseUrl.isNotEmpty;

  /// Longest wait for any request before it counts as failed.
  static const timeout = Duration(seconds: 30);
}
