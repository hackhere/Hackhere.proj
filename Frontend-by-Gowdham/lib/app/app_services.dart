import 'package:material_ui/material_ui.dart';

import '../core/api/api_client.dart';
import '../core/api/api_config.dart';
import '../core/auth/auth_session.dart';
import '../core/settings/app_settings.dart';
import '../data/repositories/auth_repository.dart';
import '../data/repositories/booking_repository.dart';
import '../data/repositories/chat_repository.dart';
import '../data/repositories/checkout_repository.dart';
import '../data/repositories/content_repository.dart';
import '../data/repositories/hotel_repository.dart';
import '../data/repositories/notification_repository.dart';
import '../data/repositories/wishlist_store.dart';

/// The session and repositories, shared by every page through [AppScope].
class AppServices {
  AppServices({ApiClient? api, AuthSession? session, AppSettings? settings})
    : session = session ?? AuthSession(),
      settings = settings ?? AppSettings(),
      api = api {
    content = ContentRepository(api);
    hotels = HotelRepository(api);
    auth = AuthRepository(api, this.session);
    chat = ChatRepository(api);
    bookings = BookingRepository(api);
    checkout = CheckoutRepository(api);
    notifications = NotificationRepository(api);
    wishlist = WishlistStore(api, this.session);
  }

  /// Uses the backend at [ApiConfig.baseUrl], or sample data when it isn't set.
  factory AppServices.fromConfig({AppSettings? settings}) {
    final session = AuthSession();
    return AppServices(
      session: session,
      settings: settings,
      api: ApiConfig.isConfigured
          ? ApiClient(
              ApiConfig.baseUrl,
              token: () => session.token,
              onUnauthorized: session.signOut,
            )
          : null,
    );
  }

  final ApiClient? api;
  final AuthSession session;

  /// Device settings, such as the theme.
  final AppSettings settings;
  late final ContentRepository content;
  late final HotelRepository hotels;
  late final AuthRepository auth;
  late final ChatRepository chat;
  late final BookingRepository bookings;
  late final CheckoutRepository checkout;
  late final NotificationRepository notifications;
  late final WishlistStore wishlist;

  /// True when pages show sample data instead of the backend's.
  bool get usesSampleData => api == null;
}

/// Makes [AppServices] available below it: `AppScope.of(context)`.
class AppScope extends InheritedWidget {
  const AppScope({super.key, required this.services, required super.child});

  final AppServices services;

  static AppServices of(BuildContext context) =>
      context.getInheritedWidgetOfExactType<AppScope>()!.services;

  @override
  bool updateShouldNotify(AppScope oldWidget) => services != oldWidget.services;
}
