import 'package:material_ui/material_ui.dart';

import '../../app/app_services.dart';
import '../../app/routes.dart';
import '../../core/api/api_exception.dart';
import '../../data/models/hotel.dart';

/// Saves or removes [hotel] from the wishlist (a heart was tapped), and tells
/// the user what happened, with Undo, View or Log in where they help.
Future<void> toggleWishlist(
  BuildContext context,
  Hotel hotel, {
  bool onWishlistPage = false,
}) async {
  final services = AppScope.of(context);
  final store = services.wishlist;
  final messenger = ScaffoldMessenger.of(context);
  // The page may close before the backend answers, so nothing below reads
  // [context] again.
  final navigator = Navigator.of(context);

  void show(String message, [SnackBarAction? action]) => messenger
    ..hideCurrentSnackBar()
    ..showSnackBar(SnackBar(content: Text(message), action: action));
  final logIn = SnackBarAction(
    label: 'Log in',
    onPressed: () => navigator.pushNamed(AppRoutes.login),
  );

  Future<void> change({required bool save}) async {
    try {
      if (save) {
        await store.add(hotel);
        show(
          services.usesSampleData
              ? "Saved ${hotel.name} for this visit. The wishlist isn't "
                    'connected yet.'
              : 'Saved ${hotel.name} to your wishlist.',
          onWishlistPage
              ? null
              : SnackBarAction(
                  label: 'View',
                  onPressed: () => navigator.pushNamed(AppRoutes.wishlist),
                ),
        );
      } else {
        await store.remove(hotel);
        show(
          'Removed ${hotel.name} from your wishlist.',
          SnackBarAction(label: 'Undo', onPressed: () => change(save: true)),
        );
      }
    } on ApiException catch (error) {
      if (error.code == ApiException.loginRequired || error.status == 401) {
        show('Log in to save hotels to your wishlist.', logIn);
      } else {
        show(
          error.code == ApiException.network ||
                  error.code == ApiException.timeout
              ? "Couldn't update your wishlist. Check your connection."
              : "Couldn't update your wishlist. Try again in a moment.",
        );
      }
    }
  }

  await change(save: !store.contains(hotel.id));
}
