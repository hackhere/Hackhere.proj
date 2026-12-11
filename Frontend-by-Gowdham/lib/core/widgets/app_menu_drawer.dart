import 'package:material_ui/material_ui.dart';

import '../../app/app_services.dart';
import '../../app/routes.dart';
import '../constants/app_colors.dart';
import 'app_logo.dart';
import 'custom_button.dart';

/// Menu opened from the hamburger at the top right of every main page.
class AppMenuDrawer extends StatelessWidget {
  const AppMenuDrawer({
    super.key,
    required this.onHome,
    required this.onOpenPage,
    this.current,
  });

  /// Goes to the homepage, or back to its top when already there.
  final VoidCallback onHome;

  /// The route of the page the menu is open on, highlighted in the list.
  final String? current;

  /// Called with the route of the tapped item.
  final ValueChanged<String> onOpenPage;

  static const _pages = [
    ('My Bookings', AppRoutes.bookings),
    ('Wishlist', AppRoutes.wishlist),
    ('Notifications', AppRoutes.notifications),
    ('Settings', AppRoutes.settings),
  ];

  @override
  Widget build(BuildContext context) {
    final session = AppScope.of(context).session;

    void closeThen(VoidCallback action) {
      Navigator.of(context).pop();
      action();
    }

    Widget item(String label, VoidCallback onTap, {bool active = false}) {
      return ListTile(
        title: Text(label, style: Theme.of(context).textTheme.titleMedium),
        selected: active,
        selectedColor: context.colors.primary,
        selectedTileColor: context.colors.tint,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
        onTap: () => closeThen(onTap),
      );
    }

    return Drawer(
      backgroundColor: context.colors.surface,
      child: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            Row(
              children: [
                const Expanded(
                  child: Padding(
                    padding: EdgeInsets.only(left: 12),
                    child: Align(
                      alignment: AlignmentDirectional.centerStart,
                      child: AppLogo(),
                    ),
                  ),
                ),
                IconButton(
                  tooltip: 'Close menu',
                  onPressed: () => Navigator.of(context).pop(),
                  icon: const Icon(Icons.close_rounded),
                ),
              ],
            ),
            const SizedBox(height: 20),
            item('Home', onHome, active: current == AppRoutes.home),
            for (final (label, route) in _pages)
              item(
                label,
                // Already open: closing the menu is enough.
                current == route ? () {} : () => onOpenPage(route),
                active: current == route,
              ),
            const SizedBox(height: 20),
            ListenableBuilder(
              listenable: session,
              builder: (context, _) {
                final user = session.user;
                if (user == null) {
                  return CustomButton(
                    label: 'Login',
                    icon: Icons.person_outline_rounded,
                    expand: true,
                    onPressed: () =>
                        closeThen(() => onOpenPage(AppRoutes.login)),
                  );
                }
                return Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    ListTile(
                      leading: CircleAvatar(
                        backgroundColor: context.colors.tint,
                        foregroundColor: context.colors.primary,
                        child: Icon(Icons.person_outline_rounded),
                      ),
                      title: Text(user.fullName),
                      subtitle: Text(user.email),
                    ),
                    const SizedBox(height: 8),
                    OutlinedButton.icon(
                      onPressed: () => closeThen(session.signOut),
                      icon: const Icon(Icons.logout_rounded),
                      label: const Text('Log out'),
                      style: OutlinedButton.styleFrom(
                        minimumSize: const Size.fromHeight(48),
                      ),
                    ),
                  ],
                );
              },
            ),
          ],
        ),
      ),
    );
  }
}
