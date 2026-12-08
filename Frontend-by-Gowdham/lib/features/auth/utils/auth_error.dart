import '../../../core/api/api_exception.dart';

/// What to tell the user when an account request fails. [action] finishes
/// "you can't … yet", such as "log in". [fallback] covers anything else.
String authErrorMessage(
  Object error, {
  required String action,
  required String fallback,
}) {
  if (error is! ApiException) return fallback;
  return switch (error.code) {
    ApiException.notConnected =>
      "The account service isn't connected yet, so you can't $action here "
          'for now.',
    'invalid_credentials' => 'Wrong email, phone number or password.',
    // Contract v0.5, section 6.1: deleting an account with a paid stay ahead.
    'has_active_bookings' =>
      'You have a paid stay coming up. Cancel your upcoming bookings first, '
          'then delete your account.',
    // Section 6.3: a request body over 1 MB.
    'request_too_large' => 'That was too much to send. Shorten it and retry.',
    'too_many_attempts' =>
      'Too many tries. Wait ${_wait(error.retryAfter)} and try again.',
    ApiException.network ||
    ApiException.timeout => 'Check your connection and try again.',
    _ when (error.status ?? 0) >= 500 =>
      'Something went wrong on our side. Try again in a moment.',
    _ => fallback,
  };
}

String _wait(int? seconds) => switch (seconds) {
  null || <= 60 => 'a minute',
  < 3600 => '${(seconds / 60).ceil()} minutes',
  _ => 'an hour',
};
