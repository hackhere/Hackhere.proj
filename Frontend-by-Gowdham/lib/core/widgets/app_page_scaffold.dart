import 'package:material_ui/material_ui.dart';

import '../constants/app_colors.dart';
import '../utils/responsive.dart';
import 'app_bottom_nav.dart';
import 'app_menu_drawer.dart';

/// Where the bottom bar and menu lead, given to each page by the app.
class AppNavigation {
  const AppNavigation({
    required this.onHome,
    required this.onSearch,
    required this.onAiChat,
    required this.onOpenPage,
  });

  final VoidCallback onHome;
  final VoidCallback onSearch;
  final VoidCallback onAiChat;

  /// Called with the route of a page picked from the menu.
  final ValueChanged<String> onOpenPage;
}

/// The frame of a page opened from the menu: title bar with the menu
/// button, the menu, and the bottom bar with no tab selected.
class AppPageScaffold extends StatelessWidget {
  const AppPageScaffold({
    super.key,
    required this.title,
    required this.route,
    required this.navigation,
    required this.body,
    this.actions = const [],
    this.bottom,
  });

  final String title;

  /// This page's route, highlighted in the menu.
  final String route;
  final AppNavigation navigation;
  final Widget body;

  /// Buttons before the menu button.
  final List<Widget> actions;

  /// Shown under the title, such as tabs.
  final PreferredSizeWidget? bottom;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: context.colors.mist,
      appBar: AppBar(
        backgroundColor: context.colors.surface,
        surfaceTintColor: Colors.transparent,
        automaticallyImplyLeading: false,
        titleSpacing: context.gutter,
        title: Text(title, style: Theme.of(context).textTheme.titleMedium),
        actions: [
          ...actions,
          Builder(
            builder: (context) => IconButton(
              tooltip: 'Open menu',
              onPressed: () => Scaffold.of(context).openEndDrawer(),
              iconSize: 28,
              icon: const Icon(Icons.menu_rounded),
            ),
          ),
          const SizedBox(width: 8),
        ],
        bottom: bottom,
      ),
      endDrawer: AppMenuDrawer(
        current: route,
        onHome: navigation.onHome,
        onOpenPage: navigation.onOpenPage,
      ),
      bottomNavigationBar: AppBottomNav(
        current: null,
        onHome: navigation.onHome,
        onSearch: navigation.onSearch,
        onAiChat: navigation.onAiChat,
      ),
      body: body,
    );
  }
}

/// Centres a page's content at a readable width, with the page gutter.
class PageColumn extends StatelessWidget {
  const PageColumn({super.key, required this.children, this.onRefresh});

  final List<Widget> children;

  /// Adds pull to refresh.
  final Future<void> Function()? onRefresh;

  @override
  Widget build(BuildContext context) {
    final list = ListView(
      physics: const AlwaysScrollableScrollPhysics(),
      padding: EdgeInsets.symmetric(horizontal: context.gutter, vertical: 20),
      children: [
        Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 880),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: children,
            ),
          ),
        ),
      ],
    );
    final refresh = onRefresh;
    return refresh == null
        ? list
        : RefreshIndicator(onRefresh: refresh, child: list);
  }
}
