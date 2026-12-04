import 'package:material_ui/material_ui.dart';

import '../../../app/routes.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/widgets/app_page_scaffold.dart';
import '../../../core/widgets/sample_data_notice.dart';
import '../../../core/widgets/status_message.dart';
import '../../../data/models/hotel.dart';
import '../../search/widgets/hotel_result_card.dart';
import '../../search/widgets/search_states.dart';

/// The hotels the user saved. The list itself lives in the app's
/// WishlistStore, so this page only shows it.
class WishlistScreen extends StatelessWidget {
  const WishlistScreen({
    super.key,
    required this.hotels,
    required this.onRemove,
    required this.onView,
    required this.onRetry,
    required this.onFindHotels,
    required this.onLogIn,
    required this.navigation,
    this.loadError,
    this.needsLogin = false,
    this.sampleData = false,
  });

  /// Null while loading.
  final List<Hotel>? hotels;

  /// Why loading failed, if it did.
  final Object? loadError;
  final ValueChanged<Hotel> onRemove;
  final ValueChanged<Hotel> onView;
  final Future<void> Function() onRetry;
  final VoidCallback onFindHotels;
  final VoidCallback onLogIn;
  final AppNavigation navigation;

  /// Shows a login prompt instead of the list.
  final bool needsLogin;

  /// Adds the "sample data" notice, when there is no backend.
  final bool sampleData;

  @override
  Widget build(BuildContext context) {
    final hotels = this.hotels;
    final List<Widget> content;
    if (needsLogin) {
      content = [
        StatusMessage.loginNeeded(
          title: 'Log in to see your wishlist',
          body: 'Hotels you save with the heart appear here.',
          onLogIn: onLogIn,
        ),
      ];
    } else if (loadError case final error?) {
      content = [
        StatusMessage.loadFailed('your wishlist', error, onRetry: onRetry),
      ];
    } else if (hotels == null) {
      content = [const LoadingResults(count: 2, label: 'Loading wishlist')];
    } else if (hotels.isEmpty) {
      content = [
        StatusMessage(
          icon: Icons.favorite_border_rounded,
          title: 'No saved hotels yet',
          body: 'Tap the heart on a hotel to save it here.',
          actionLabel: 'Find hotels',
          onAction: onFindHotels,
        ),
      ];
    } else {
      content = [
        Text(
          Formatters.count(hotels.length, 'saved hotel'),
          style: Theme.of(context).textTheme.titleMedium
              ?.copyWith(color: context.colors.textMuted),
        ),
        const SizedBox(height: 16),
        Column(
          spacing: 16,
          children: [
            for (final hotel in hotels)
              HotelResultCard(
                key: ValueKey(hotel.id),
                hotel: hotel,
                nights: null,
                rooms: 1,
                saved: true,
                onToggleSaved: () => onRemove(hotel),
                onView: () => onView(hotel),
              ),
          ],
        ),
      ];
    }

    return AppPageScaffold(
      title: 'Wishlist',
      route: AppRoutes.wishlist,
      navigation: navigation,
      body: PageColumn(
        onRefresh: needsLogin || sampleData ? null : onRetry,
        children: [
          if (sampleData && !needsLogin) ...[
            const Align(
              alignment: AlignmentDirectional.centerStart,
              child: SampleDataNotice(
                message:
                    "Sample mode: saved hotels are kept until you close the "
                    "app.",
              ),
            ),
            const SizedBox(height: 16),
          ],
          ...content,
        ],
      ),
    );
  }
}
