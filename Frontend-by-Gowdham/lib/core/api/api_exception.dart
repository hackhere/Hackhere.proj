/// Why a backend request failed. Pages pick their message from [code];
/// [message] is for logs only.
class ApiException implements Exception {
  const ApiException(
    this.code, {
    this.status,
    this.message = '',
    this.field,
    this.retryAfter,
  });

  /// The backend answered with an error body (see API_CONTRACT.md, Errors).
  factory ApiException.fromResponse(int status, Object? body) {
    final error = body is Map<String, dynamic> ? body['error'] : null;
    if (error is! Map<String, dynamic>) {
      return ApiException('http_$status', status: status);
    }
    return ApiException(
      error['code'] as String? ?? 'http_$status',
      status: status,
      message: error['message'] as String? ?? '',
      field: error['field'] as String?,
      retryAfter: (error['retryAfter'] as num?)?.toInt(),
    );
  }

  /// No answer at all: offline, server down or blocked.
  static const network = 'network';

  /// No answer within [ApiConfig.timeout].
  static const timeout = 'timeout';

  /// The answer wasn't the JSON the contract describes.
  static const badResponse = 'bad_response';

  /// The page needs a logged-in user and nobody is logged in.
  static const loginRequired = 'login_required';

  /// `API_BASE_URL` isn't set, so this feature has no backend to call.
  static const notConnected = 'not_connected';

  final String code;
  final int? status;
  final String message;

  /// The request field that was wrong, such as `email`.
  final String? field;

  /// Seconds to wait, with `429`.
  final int? retryAfter;

  bool get isNotConnected => code == notConnected;

  @override
  String toString() => 'ApiException($code, $status, $message)';
}
