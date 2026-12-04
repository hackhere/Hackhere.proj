/// Homepage copy. Change [appName] to rebrand the Flutter UI.
abstract final class AppStrings {
  static const appName = 'Travel Verse';

  /// Shown in Settings. Keep in step with `version` in pubspec.yaml.
  static const appVersion = '1.0.0';

  static const heroTitle = 'Discover Stays Beyond Imagination.';
  static const heroSubtitle =
      'Find your perfect stay, explore hotels in 3D and experience every room before you book.';

  static const loginTitle = 'Welcome back';
  static const loginSubtitle =
      'Log in to see your bookings, wishlist and saved offers.';
  static const loginPhotoTitle = 'Your next stay starts here.';
  static const loginPhotoSubtitle =
      'Keep your trips, favourite hotels and offers in one place.';

  static const loginFailed =
      "We couldn't log you in. Check your connection and try again.";

  static const resetTitle = 'Forgot your password?';
  static const resetSubtitle =
      "Enter the email or phone number you use with $appName. We'll send you a link to set a new password.";
  static const resetSendFailed =
      "We couldn't send the link. Check your connection and try again.";

  static const signUpTitle = 'Create your account';
  static const signUpSubtitle =
      'Book faster, save hotels to your wishlist and keep every trip in one place.';
  static const signUpFailed =
      "We couldn't create your account. Check your connection and try again.";

  static const chatTitle = 'Travel Assistant';
  static const chatGreeting = "Hi! I'm your travel assistant.";
  static const chatIntro =
      "Tell me where you're going, your budget or what you'd like to be near, and I'll suggest hotels.";
  static const chatFailed =
      "Sorry, I couldn't answer that. Check your connection and try again.";

  static const offersTitle = 'Offers for Your Next Stay.';
  static const offersDescription =
      'Pick an offer, copy its code and use it when you book.';
}
