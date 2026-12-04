import 'package:material_ui/material_ui.dart';

import '../core/widgets/app_page_scaffold.dart';
import '../data/mock_data/sample_chat_data.dart';
import '../data/models/account_identifier.dart';
import '../data/models/booking.dart';
import '../data/models/hotel.dart';
import '../data/models/hotel_search_criteria.dart';
import '../data/models/hotel_suggestion.dart';
import '../features/ai_chat/screens/ai_chat_screen.dart';
import '../features/auth/screens/forgot_password_screen.dart';
import '../features/auth/screens/login_screen.dart';
import '../features/auth/screens/sign_up_screen.dart';
import '../features/bookings/screens/bookings_screen.dart';
import '../features/home/screens/home_screen.dart';
import '../features/notifications/screens/notifications_screen.dart';
import '../features/placeholder/coming_soon_screen.dart';
import '../features/search/screens/search_screen.dart';
import '../features/settings/screens/settings_screen.dart';
import '../features/wishlist/screens/wishlist_screen.dart';
import '../features/wishlist/wishlist_actions.dart';
import 'app_services.dart';

/// Every page in the app, and how to move between them.
///
/// Pages that are not built yet (see docs/FRONTEND_PLAN.md: hotel details
/// and the policy pages) open [ComingSoonScreen].
abstract final class AppRoutes {
  static const home = '/';

  /// Argument: [HotelSearchCriteria] from the homepage, or nothing.
  static const searchResults = '/hotels';
  static const aiChat = '/ai-chat';

  /// Argument: the [Hotel], [HotelSuggestion] or [Booking] to show.
  static const hotelDetails = '/hotel';
  static const bookings = '/bookings';
  static const wishlist = '/wishlist';
  static const notifications = '/notifications';
  static const settings = '/settings';
  static const login = '/login';
  static const signUp = '/signup';

  /// Argument: what was typed on the login page, to fill in.
  static const forgotPassword = '/forgot-password';

  /// Login and create account replace each other, so only one account page
  /// is ever open above the page the user came from: closing it returns there.
  static void switchAuthPage(BuildContext context, String route) =>
      Navigator.of(context).pushReplacementNamed(route);

  /// Back to the homepage, closing everything above it.
  static void goHome(BuildContext context) =>
      Navigator.of(context).popUntil((route) => route.isFirst);

  /// Opens a bottom bar page in place of the current one, so the back
  /// button always leads to the homepage.
  static void openTab(BuildContext context, String route, [Object? args]) =>
      Navigator.of(context).pushNamedAndRemoveUntil(
        route,
        (route) => route.isFirst,
        arguments: args,
      );

  /// Opens a page on top of the current one.
  static void open(BuildContext context, String route, [Object? args]) =>
      Navigator.of(context).pushNamed(route, arguments: args);

  static Route<void> onGenerateRoute(RouteSettings route) {
    final args = route.arguments;
    return MaterialPageRoute(
      settings: route,
      builder: (context) {
        final services = AppScope.of(context);
        void openPage(String name) => open(context, name);
        void logIn() => open(context, login);
        // The policy pages aren't written yet.
        void openPolicy(String title) => Navigator.of(context).push(
          MaterialPageRoute<void>(
            builder: (_) => ComingSoonScreen(title: title),
          ),
        );
        void findHotels() => openTab(context, searchResults);
        final navigation = AppNavigation(
          onHome: () => goHome(context),
          onSearch: findHotels,
          onAiChat: () => openTab(context, aiChat),
          onOpenPage: openPage,
        );
        final session = services.session;
        final wishlist = services.wishlist;

        /// Pages of the user's own data. With a backend they need a login,
        /// and they start again when the user logs in or out.
        Widget account(Widget Function(bool needsLogin) page) =>
            ListenableBuilder(
              listenable: session,
              builder: (context, _) => KeyedSubtree(
                key: ValueKey(session.user?.id),
                child: page(!services.usesSampleData && !session.isLoggedIn),
              ),
            );

        return switch (route.name) {
          searchResults => ListenableBuilder(
            listenable: wishlist,
            builder: (context, _) => SearchScreen(
              onSearch: services.hotels.search,
              initial: args is HotelSearchCriteria ? args : null,
              sampleData: services.usesSampleData,
              onViewHotel: (hotel, _) => open(context, hotelDetails, hotel),
              onHome: () => goHome(context),
              onAiChat: () => openTab(context, aiChat),
              onOpenPage: openPage,
              savedIds: wishlist.ids,
              onToggleSaved: (hotel) => toggleWishlist(context, hotel),
            ),
          ),
          aiChat => AiChatScreen(
            onAsk: services.chat.reply,
            suggestedPrompts: SampleChatData.suggestedPrompts,
            onViewHotel: (hotel) => open(context, hotelDetails, hotel),
            footnote: services.usesSampleData
                ? "Sample answers: the AI assistant isn't connected yet."
                : null,
            onHome: () => goHome(context),
            onSearch: () => openTab(context, searchResults),
            onOpenPage: openPage,
          ),
          hotelDetails => ComingSoonScreen(
            title: switch (args) {
              Hotel() => args.name,
              HotelSuggestion() => args.name,
              Booking() => args.hotelName,
              _ => 'Hotel details',
            },
            details: switch (args) {
              Hotel() => '${args.area}, ${args.city}',
              HotelSuggestion() => '${args.area}, ${args.city}',
              Booking() => '${args.area}, ${args.city}',
              _ => null,
            },
          ),
          bookings => account(
            (needsLogin) => BookingsScreen(
              onLoad: services.bookings.list,
              onViewHotel: (booking) => open(context, hotelDetails, booking),
              onFindHotels: findHotels,
              onLogIn: logIn,
              navigation: navigation,
              needsLogin: needsLogin,
              sampleData: services.usesSampleData,
            ),
          ),
          AppRoutes.wishlist => account(
            (needsLogin) => ListenableBuilder(
              listenable: wishlist,
              builder: (context, _) => WishlistScreen(
                hotels: wishlist.hotels,
                loadError: wishlist.error,
                onRemove: (hotel) =>
                    toggleWishlist(context, hotel, onWishlistPage: true),
                onView: (hotel) => open(context, hotelDetails, hotel),
                onRetry: wishlist.load,
                onFindHotels: findHotels,
                onLogIn: logIn,
                navigation: navigation,
                needsLogin: needsLogin,
                sampleData: services.usesSampleData,
              ),
            ),
          ),
          notifications => account(
            (needsLogin) => NotificationsScreen(
              onLoad: services.notifications.list,
              onMarkRead: services.notifications.markRead,
              onMarkAllRead: services.notifications.markAllRead,
              onLogIn: logIn,
              navigation: navigation,
              needsLogin: needsLogin,
              sampleData: services.usesSampleData,
            ),
          ),
          settings => ListenableBuilder(
            listenable: Listenable.merge([services.settings, session]),
            builder: (context, _) => SettingsScreen(
              themeMode: services.settings.themeMode,
              onThemeModeChanged: services.settings.setThemeMode,
              user: session.user,
              onLogIn: logIn,
              onSignUp: () => open(context, signUp),
              onSaveProfile: services.auth.updateProfile,
              onSendPasswordLink: () => services.auth.requestPasswordReset(
                AccountIdentifier.email(session.user!.email),
              ),
              onLogOut: session.signOut,
              onDeleteAccount: services.auth.deleteAccount,
              onOpenPolicy: openPolicy,
              navigation: navigation,
            ),
          ),
          login => LoginScreen(
            onLogin: (credentials) async {
              await services.auth.login(credentials);
              if (context.mounted) Navigator.of(context).pop();
            },
            onForgotPassword: (typed) => open(context, forgotPassword, typed),
            onSignUp: () => switchAuthPage(context, signUp),
          ),
          signUp => SignUpScreen(
            onCreateAccount: (details) async {
              await services.auth.signUp(details);
              if (context.mounted) Navigator.of(context).pop();
            },
            onLogIn: () => switchAuthPage(context, login),
            onOpenPolicy: openPolicy,
          ),
          forgotPassword => ForgotPasswordScreen(
            initialAccount: args is String ? args : '',
            onSendReset: services.auth.requestPasswordReset,
            onBackToLogin: () => Navigator.of(context).pop(),
          ),
          _ => const HomeScreen(),
        };
      },
    );
  }
}
