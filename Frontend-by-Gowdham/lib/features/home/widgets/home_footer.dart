import 'package:material_ui/material_ui.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/constants/app_strings.dart';
import '../../../core/utils/responsive.dart';
import '../../../core/widgets/app_logo.dart';
import '../../../core/widgets/section_container.dart';

class HomeFooter extends StatelessWidget {
  const HomeFooter({super.key, required this.onOpenPage});

  /// Called with the title of the tapped link.
  final ValueChanged<String> onOpenPage;

  static const _pages = [
    'About Us',
    'Contact Us',
    'Help Centre',
    'Privacy Policy',
    'Terms and Conditions',
  ];

  static const _socials = [
    ('Instagram', IconData(0xf16d, fontFamily: 'SocialIcons')),
    ('Facebook', IconData(0xf39e, fontFamily: 'SocialIcons')),
    ('X', IconData(0xe61b, fontFamily: 'SocialIcons')),
    ('YouTube', IconData(0xf167, fontFamily: 'SocialIcons')),
  ];

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final muted = text.bodySmall?.copyWith(color: AppColors.tint);

    final brand = Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const AppLogo(onDark: true),
        const SizedBox(height: 14),
        ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 320),
          child: Text(
            AppStrings.footerTagline,
            style: text.bodyMedium?.copyWith(color: AppColors.tint),
          ),
        ),
      ],
    );
    final links = Wrap(
      spacing: 4,
      children: [
        for (final page in _pages)
          TextButton(
            onPressed: () => onOpenPage(page),
            style: TextButton.styleFrom(
              foregroundColor: Colors.white,
              textStyle: text.labelMedium,
              minimumSize: const Size(0, 48),
            ),
            child: Text(page),
          ),
      ],
    );
    final socials = Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        for (final (name, icon) in _socials)
          IconButton(
            tooltip: name,
            onPressed: () => onOpenPage('$name page'),
            color: Colors.white,
            icon: Icon(icon, size: 20),
          ),
      ],
    );
    final copyright = Text(
      '© ${DateTime.now().year} ${AppStrings.appName}. All rights reserved.',
      style: muted,
    );

    return SectionContainer(
      color: AppColors.primary,
      padding: EdgeInsets.only(
        top: 56,
        bottom: 28 + MediaQuery.paddingOf(context).bottom,
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (context.isDesktop)
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Expanded(child: brand),
                const SizedBox(width: 32),
                links,
              ],
            )
          else ...[
            brand,
            const SizedBox(height: 24),
            // Lines the link text up with the logo above.
            Transform.translate(offset: const Offset(-12, 0), child: links),
          ],
          const SizedBox(height: 32),
          const Divider(height: 1, color: AppColors.primaryRaised),
          const SizedBox(height: 16),
          if (context.isMobile) ...[
            Transform.translate(offset: const Offset(-12, 0), child: socials),
            const SizedBox(height: 8),
            copyright,
          ] else
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [copyright, socials],
            ),
        ],
      ),
    );
  }
}
