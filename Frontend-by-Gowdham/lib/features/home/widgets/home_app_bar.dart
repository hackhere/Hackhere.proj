import 'package:material_ui/material_ui.dart';

import '../../../app/theme.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/utils/responsive.dart';
import '../../../core/widgets/app_logo.dart';
import '../../../core/widgets/custom_button.dart';
import '../../../core/widgets/section_container.dart';

/// Pinned top bar: transparent over the hero, white once scrolled.
class HomeAppBar extends StatelessWidget {
  const HomeAppBar({
    super.key,
    required this.scrolled,
    required this.onLogo,
    required this.onLogin,
    required this.onOpenMenu,
    this.userName,
  });

  static const double height = 76;

  final bool scrolled;
  final VoidCallback onLogo;
  final VoidCallback onLogin;
  final VoidCallback onOpenMenu;

  /// First name of the logged-in user; null shows the Login button.
  final String? userName;

  @override
  Widget build(BuildContext context) {
    final onDark = !scrolled;

    return AnimatedContainer(
      duration: const Duration(milliseconds: 220),
      decoration: BoxDecoration(
        color: scrolled
            ? context.colors.surface
            : context.colors.surface.withAlpha(0),
        boxShadow: scrolled ? AppTheme.softShadow : null,
      ),
      padding: EdgeInsets.only(
        top: MediaQuery.paddingOf(context).top,
        left: context.gutter,
        right: context.gutter,
      ),
      child: Center(
        heightFactor: 1,
        child: ConstrainedBox(
          constraints: const BoxConstraints(
            maxWidth: SectionContainer.maxWidth,
          ),
          child: SizedBox(
            height: height,
            child: Row(
              children: [
                // All the free space, so the name is only shortened when
                // the screen really is too narrow for it.
                Expanded(
                  child: Align(
                    alignment: AlignmentDirectional.centerStart,
                    child: Semantics(
                      button: true,
                      child: InkWell(
                        onTap: onLogo,
                        borderRadius: BorderRadius.circular(
                          AppTheme.radiusSmall,
                        ),
                        child: Padding(
                          padding: const EdgeInsets.symmetric(vertical: 8),
                          child: AppLogo(onDark: onDark),
                        ),
                      ),
                    ),
                  ),
                ),
                if (!context.isMobile)
                  CustomButton(
                    label: userName ?? 'Login',
                    icon: Icons.person_outline_rounded,
                    compact: true,
                    style: onDark
                        ? CustomButtonStyle.accent
                        : CustomButtonStyle.primary,
                    // Logged in, the account options are in the menu.
                    onPressed: userName == null ? onLogin : onOpenMenu,
                  ),
                const SizedBox(width: 8),
                IconButton(
                  tooltip: 'Open menu',
                  onPressed: onOpenMenu,
                  iconSize: 28,
                  color: onDark ? Colors.white : context.colors.ink,
                  icon: const Icon(Icons.menu_rounded),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
