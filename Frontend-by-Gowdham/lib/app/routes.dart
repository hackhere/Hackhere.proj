import 'package:material_ui/material_ui.dart';

import '../data/models/hotel.dart';
import '../data/models/hotel_search_criteria.dart';
import '../features/home/screens/home_screen.dart';
import '../features/placeholder/coming_soon_screen.dart';

/// Every destination in the app.
///
/// Only [home] is built. The others open [ComingSoonScreen] and already receive
/// the arguments their real screens will need, so replacing one means changing
/// a single case in [onGenerateRoute].
abstract final class AppRoutes {
  static const home = '/';

  /// Optional argument: [HotelSearchCriteria].
  static const searchResults = '/hotels';

  /// Argument: [Hotel].
  static const hotelDetails = '/hotel';
  static const assistant = '/assistant';
  static const bookings = '/bookings';
  static const login = '/login';

  /// Argument: the page title as a [String].
  static const info = '/info';

  static Route<void> onGenerateRoute(RouteSettings settings) {
    final args = settings.arguments;
    final Widget screen = switch (settings.name) {
      searchResults => ComingSoonScreen(
        title: 'Hotel search',
        details: args is HotelSearchCriteria ? args.summary : 'All hotels',
      ),
      hotelDetails => ComingSoonScreen(
        title: args is Hotel ? args.name : 'Hotel details',
        details: args is Hotel ? '${args.area}, ${args.city}' : null,
      ),
      assistant => const ComingSoonScreen(title: 'AI assistant'),
      bookings => const ComingSoonScreen(title: 'My bookings'),
      login => const ComingSoonScreen(title: 'Login and profile'),
      info => ComingSoonScreen(title: args is String ? args : 'Information'),
      _ => const HomeScreen(),
    };
    return MaterialPageRoute(settings: settings, builder: (_) => screen);
  }
}
