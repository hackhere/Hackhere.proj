import 'package:material_ui/material_ui.dart';

import '../../../app/theme.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/utils/responsive.dart';
import '../../../core/widgets/app_logo.dart';
import '../../../core/widgets/custom_button.dart';
import '../../../core/widgets/hover_builder.dart';
import '../../../core/widgets/section_container.dart';
import '../home_section.dart';

/// Pinned navigation: transparent over the hero, white once scrolled.
class HomeAppBar extends StatelessWidget {
  const HomeAppBar({
    super.key,
    required this.activeSection,
    required this.scrolled,
    required this.onSectionSelected,
    required this.onBookings,
    required this.onLogin,
    required this.onOpenMenu,
  });

  static const double height = 76;

  final HomeSection activeSection;
  final bool scrolled;
  final ValueChanged<HomeSection> onSectionSelected;
  final VoidCallback onBookings;
  final VoidCallback onLogin;
  final VoidCallback onOpenMenu;

  @override
  Widget build(BuildContext context) {
    final onDark = !scrolled;
    final showAllItems = context.screenWidth >= Breakpoints.fullNavigation;

    return AnimatedContainer(
      duration: const Duration(milliseconds: 220),
      decoration: BoxDecoration(
        color: scrolled ? AppColors.surface : AppColors.surface.withAlpha(0),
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
                Semantics(
                  button: true,
                  child: InkWell(
                    onTap: () => onSectionSelected(HomeSection.home),
                    borderRadius: BorderRadius.circular(AppTheme.radiusSmall),
                    child: Padding(
                      padding: const EdgeInsets.symmetric(vertical: 8),
                      child: AppLogo(onDark: onDark),
                    ),
                  ),
                ),
                const Spacer(),
                if (showAllItems) ...[
                  for (final section in HomeSection.navigationOrder)
                    _NavItem(
                      label: section.label,
                      active: section == activeSection,
                      onDark: onDark,
                      onTap: () => onSectionSelected(section),
                    ),
                  _NavItem(
                    label: 'My Bookings',
                    active: false,
                    onDark: onDark,
                    onTap: onBookings,
                  ),
                  const SizedBox(width: 16),
                ],
                if (!context.isMobile)
                  CustomButton(
                    label: 'Login',
                    icon: Icons.person_outline_rounded,
                    compact: true,
                    style: onDark
                        ? CustomButtonStyle.accent
                        : CustomButtonStyle.primary,
                    onPressed: onLogin,
                  ),
                if (!showAllItems) ...[
                  const SizedBox(width: 8),
                  IconButton(
                    tooltip: 'Open menu',
                    onPressed: onOpenMenu,
                    iconSize: 28,
                    color: onDark ? Colors.white : AppColors.ink,
                    icon: const Icon(Icons.menu_rounded),
                  ),
                ],
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _NavItem extends StatelessWidget {
  const _NavItem({
    required this.label,
    required this.active,
    required this.onDark,
    required this.onTap,
  });

  final String label;
  final bool active;
  final bool onDark;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final color = onDark ? Colors.white : AppColors.ink;
    return HoverBuilder(
      builder: (context, hovered) => Semantics(
        button: true,
        selected: active,
        child: InkWell(
          onTap: onTap,
          borderRadius: BorderRadius.circular(AppTheme.radiusSmall),
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Text(
                  label,
                  style: Theme.of(context).textTheme.titleSmall
                      ?.copyWith(color: color),
                ),
                const SizedBox(height: 4),
                AnimatedContainer(
                  duration: const Duration(milliseconds: 200),
                  height: 3,
                  width: active ? 24 : (hovered ? 12 : 0),
                  decoration: BoxDecoration(
                    color: onDark ? AppColors.accentLight : AppColors.accent,
                    borderRadius: BorderRadius.circular(2),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
