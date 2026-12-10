import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import '../core/widgets/app_page_scaffold.dart';
import '../data/mock_data/sample_chat_data.dart';
import '../data/models/account_identifier.dart';
import '../data/models/booking.dart';
import '../data/models/hotel.dart';
import '../data/models/hotel_details.dart';
import '../data/models/hotel_search_criteria.dart';
import '../data/models/hotel_search_query.dart';
import '../data/models/hotel_suggestion.dart';
import '../features/ai_chat/chat_history.dart';
import '../features/ai_chat/screens/ai_chat_screen.dart';
import '../features/auth/screens/forgot_password_screen.dart';
import '../features/auth/screens/login_screen.dart';
import '../features/auth/screens/sign_up_screen.dart';
import '../features/booking/screens/booking_screen.dart';
import '../features/checkout/screens/checkout_screen.dart';
import '../features/bookings/screens/bookings_screen.dart';
import '../features/home/screens/home_screen.dart';
import '../features/hotel_details/screens/hotel_details_screen.dart';
import '../features/hotel_map/screens/hotel_map_screen.dart';
import '../features/notifications/screens/notifications_screen.dart';
import '../features/pick_room/screens/pick_room_screen.dart';
import '../features/placeholder/coming_soon_screen.dart';
import '../features/search/screens/search_screen.dart';
import '../features/select_room/screens/select_room_screen.dart';
import '../features/settings/screens/settings_screen.dart';
import '../features/wishlist/screens/wishlist_screen.dart';
import '../features/wishlist/wishlist_actions.dart';
import 'app_services.dart';

/// What the map page gets: the search results, in their order, and the
/// query that found them.
typedef HotelMapArgs = ({List<Hotel> hotels, HotelSearchQuery query});

/// A hotel opened from search results, with the search's dates and guests,
/// so the details page shows the same prices.
typedef HotelDetailsArgs = ({Hotel hotel, HotelSearchQuery query});

/// The room page for one hotel, with the dates and guests if chosen.
typedef SelectRoomArgs = ({
  String hotelId,
  String hotelName,
  HotelSearchQuery? query,
});

/// Booking a room type, with the room picked on the floor plan when the
/// backend has one (both null: the hotel assigns the room).
typedef BookArgs = ({
  String hotelId,
  String hotelName,
  HotelRoom room,
  int? floor,
  String? roomNumber,
  HotelSearchQuery? query,
});

/// Looking around and picking the exact room of a chosen room type.
typedef PickRoomArgs = ({
  String hotelId,
  String hotelName,
  HotelRoom room,

  /// The hotel's `has360 || has3d` (contract v0.5, section 5.1).
  bool hasTours,
  HotelSearchQuery? query,
});

/// Every page in the app, and how to move between them.
///
/// Pages that are not built yet (see docs/FRONTEND_PLAN.md: the policy
/// pages) open [ComingSoonScreen].
abstract final class AppRoutes {
  static const home = '/';

  /// Argument: [HotelSearchCriteria] from the homepage, or nothing.
  static const searchResults = '/hotels';

  /// Argument: a [HotelMapArgs], the search results to show on a map.
  static const hotelMap = '/hotels/map';
  static const aiChat = '/ai-chat';

  /// Argument: [HotelDetailsArgs] from search, or the [Hotel],
  /// [HotelSuggestion] or [Booking] to show (usual prices, no dates).
  static const hotelDetails = '/hotel';

  /// Argument: a [SelectRoomArgs].
  static const selectRoom = '/hotel/rooms';

  /// Argument: a [PickRoomArgs].
  static const pickRoom = '/hotel/rooms/pick';

  /// Argument: a [BookArgs].
  static const book = '/book';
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

  /// The hotel details page. The wishlist heart updates as it changes.
  static Widget _details(
    BuildContext context,
    String id,
    String name,
    HotelSearchQuery? query,
  ) {
    final services = AppScope.of(context);
    return ListenableBuilder(
      listenable: services.wishlist,
      builder: (context, _) => HotelDetailsScreen(
        hotelId: id,
        title: name,
        query: query,
        onLoad: (id, query) => services.hotels.details(id, query: query),
        onLoadReviews: services.hotels.reviews,
        onAsk: services.hotels.ask,
        onCheckAsk: services.hotels.supportsAsk,
        onLoadTours: services.hotels.tours,
        onLoadTour: services.hotels.tour,
        onOpenMaps: (uri) => launchUrl(uri),
        savedIds: services.wishlist.ids,
        onToggleSaved: (hotel) => toggleWishlist(context, hotel),
        onSelectRoom: (details, query) => open(context, selectRoom, (
          hotelId: details.hotel.id,
          hotelName: details.hotel.name,
          query: query,
        )),
        sampleData: services.usesSampleData,
      ),
    );
  }

  /// Choosing a room type leads to looking around and picking the room.
  static Widget _selectRoom(BuildContext context, SelectRoomArgs args) {
    final services = AppScope.of(context);
    return SelectRoomScreen(
      hotelId: args.hotelId,
      hotelName: args.hotelName,
      query: args.query,
      onLoad: (id, query) => services.hotels.details(id, query: query),
      onAsk: services.hotels.ask,
      onCheckAsk: services.hotels.supportsAsk,
      onLoadTours: services.hotels.tours,
      onLoadTour: services.hotels.tour,
      onSelect: (details, room, query) => open(context, pickRoom, (
        hotelId: details.hotel.id,
        hotelName: details.hotel.name,
        room: room,
        hasTours: details.has360 || details.has3d,
        query: query,
      )),
      sampleData: services.usesSampleData,
    );
  }

  /// Continuing opens the booking page. With nothing to look at or pick,
  /// the booking page replaces this one, so back returns to the rooms.
  static Widget _pickRoom(BuildContext context, PickRoomArgs args) {
    final services = AppScope.of(context);
    BookArgs booking(HotelRoom room, RoomPick pick) => (
      hotelId: args.hotelId,
      hotelName: args.hotelName,
      room: room,
      floor: pick.floor,
      roomNumber: pick.roomNumber,
      query: args.query,
    );
    return PickRoomScreen(
      hotelId: args.hotelId,
      hotelName: args.hotelName,
      room: args.room,
      hasTours: args.hasTours,
      query: args.query,
      onLoadLayout: (hotelId, roomId, query) =>
          services.hotels.layout(hotelId, roomId, query: query),
      onLoadTours: services.hotels.tours,
      onLoadTour: services.hotels.tour,
      onContinue: (room, pick) => open(context, book, booking(room, pick)),
      onSkip: () => Navigator.of(context).pushReplacementNamed(
        book,
        arguments: booking(args.room, (floor: null, roomNumber: null)),
      ),
      sampleData: services.usesSampleData,
    );
  }

  /// The booking page. Logging in keeps it open and fills in the guest.
  /// Continuing opens checkout; payment there is still a placeholder.
  static Widget _book(BuildContext context, BookArgs args) {
    final services = AppScope.of(context);
    final session = services.session;
    return ListenableBuilder(
      listenable: session,
      builder: (context, _) => BookingScreen(
        hotelId: args.hotelId,
        hotelName: args.hotelName,
        destination: args.query?.destination ?? '',
        room: args.room,
        floor: args.floor,
        roomNumber: args.roomNumber,
        query: args.query,
        user: session.user,
        needsLogin: !services.usesSampleData && !session.isLoggedIn,
        onLogIn: () => open(context, login),
        onPrice: (query) async {
          final details = await services.hotels.details(
            args.hotelId,
            query: query,
          );
          return details.rooms.firstWhere((room) => room.id == args.room.id);
        },
        onContinue: (request) => Navigator.of(context).push(
          MaterialPageRoute<void>(
            builder: (_) => CheckoutScreen(
              request: request,
              onQuote: (request, offerCode) =>
                  services.checkout.quote(request, offerCode: offerCode),
              onBook: services.checkout.book,
              // Payment isn't built yet: confirm without paying.
              onConfirm: services.checkout.confirmWithoutPaying,
              onMyBookings: () => openTab(context, bookings),
              onHome: () => goHome(context),
            ),
          ),
        ),
        sampleData: services.usesSampleData,
      ),
    );
  }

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
              onViewHotel: (hotel, query) =>
                  open(context, hotelDetails, (hotel: hotel, query: query)),
              onShowMap: (hotels, query) =>
                  open(context, hotelMap, (hotels: hotels, query: query)),
              onHome: () => goHome(context),
              onAiChat: () => openTab(context, aiChat),
              onOpenPage: openPage,
              savedIds: wishlist.ids,
              onToggleSaved: (hotel) => toggleWishlist(context, hotel),
            ),
          ),
          hotelMap => switch (args) {
            HotelMapArgs(:final hotels, :final query) => HotelMapScreen(
              hotels: hotels,
              destination: query.destination,
              onViewHotel: (hotel) =>
                  open(context, hotelDetails, (hotel: hotel, query: query)),
              onOpenLink: (uri) => launchUrl(uri),
            ),
            _ => const ComingSoonScreen(title: 'Map'),
          },
          aiChat => AiChatScreen(
            onAsk: services.chat.reply,
            history: services.usesSampleData
                ? null
                : AccountChatHistory(services.chat, services.session),
            onLogin: () => open(context, login),
            suggestedPrompts: SampleChatData.suggestedPrompts,
            onViewHotel: (hotel) => open(context, hotelDetails, hotel),
            footnote: services.usesSampleData
                ? "Sample answers: the AI assistant isn't connected yet."
                : null,
            onHome: () => goHome(context),
            onSearch: () => openTab(context, searchResults),
            onOpenPage: openPage,
          ),
          hotelDetails => switch (args) {
            HotelDetailsArgs(:final hotel, :final query) => _details(
              context,
              hotel.id,
              hotel.name,
              query,
            ),
            Hotel() => _details(context, args.id, args.name, null),
            HotelSuggestion() => _details(context, args.id, args.name, null),
            Booking() => _details(context, args.hotelId, args.hotelName, null),
            _ => const ComingSoonScreen(title: 'Hotel details'),
          },
          selectRoom => switch (args) {
            SelectRoomArgs() => _selectRoom(context, args),
            _ => const ComingSoonScreen(title: 'Choose a room'),
          },
          pickRoom => switch (args) {
            PickRoomArgs() => _pickRoom(context, args),
            _ => const ComingSoonScreen(title: 'Pick your room'),
          },
          book => switch (args) {
            BookArgs() => _book(context, args),
            _ => const ComingSoonScreen(title: 'Review and book'),
          },
          bookings => account(
            (needsLogin) => BookingsScreen(
              onLoad: services.bookings.list,
              onViewHotel: (booking) => open(context, hotelDetails, booking),
              onFindHotels: findHotels,
              onLogIn: logIn,
              navigation: navigation,
              needsLogin: needsLogin,
              sampleData: services.usesSampleData,
              onPreviewCancel: services.usesSampleData
                  ? null
                  : services.checkout.cancellation,
              onCancel: services.usesSampleData
                  ? null
                  : services.checkout.cancel,
              onLoadReview: services.usesSampleData
                  ? null
                  : services.checkout.myReview,
              onWriteReview: services.usesSampleData
                  ? null
                  : services.checkout.writeReview,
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
