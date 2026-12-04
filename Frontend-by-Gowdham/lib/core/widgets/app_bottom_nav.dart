import 'package:material_ui/material_ui.dart';

import '../constants/app_colors.dart';

/// The pages the bottom bar switches between.
enum AppTab { home, search, aiChat }

/// Bottom navigation, shown on every screen size. [current] is highlighted;
/// tapping it again calls its callback too (for example to scroll to the top).
/// Pages opened from the menu pass null, so no tab looks selected.
class AppBottomNav extends StatelessWidget {
  const AppBottomNav({
    super.key,
    required this.current,
    required this.onHome,
    required this.onSearch,
    required this.onAiChat,
  });

  final AppTab? current;
  final VoidCallback onHome;
  final VoidCallback onSearch;
  final VoidCallback onAiChat;

  @override
  Widget build(BuildContext context) {
    // NavigationBar always selects something: with no current tab, the
    // selected item is drawn like the others.
    final theme = Theme.of(context).navigationBarTheme;
    final plain = current != null
        ? theme
        : theme.copyWith(
            indicatorColor: Colors.transparent,
            iconTheme: WidgetStatePropertyAll(
              IconThemeData(color: context.colors.textMuted),
            ),
            labelTextStyle: WidgetStatePropertyAll(
              theme.labelTextStyle?.resolve(const {}),
            ),
          );
    return DecoratedBox(
      decoration: BoxDecoration(
        color: context.colors.surface,
        border: Border(top: BorderSide(color: context.colors.line)),
      ),
      // Keeps the three items together on wide screens.
      child: Center(
        heightFactor: 1,
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 520),
          child: NavigationBarTheme(
            data: plain,
            child: NavigationBar(
              // The box above paints the background and its top border.
              backgroundColor: Colors.transparent,
              selectedIndex: current?.index ?? 0,
              onDestinationSelected: (index) =>
                  [onHome, onSearch, onAiChat][index](),
              destinations: [
                NavigationDestination(
                  icon: const Icon(Icons.home_outlined),
                  selectedIcon: current == null
                      ? null
                      : const Icon(Icons.home_rounded),
                  label: 'Home',
                ),
                const NavigationDestination(
                  icon: Icon(Icons.search_rounded),
                  label: 'Search',
                ),
                const NavigationDestination(
                  icon: Icon(Icons.chat_bubble_outline_rounded),
                  selectedIcon: Icon(Icons.chat_bubble_rounded),
                  label: 'AI Chat',
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
