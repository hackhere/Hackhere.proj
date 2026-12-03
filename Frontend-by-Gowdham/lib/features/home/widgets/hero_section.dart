import 'package:material_ui/material_ui.dart';

import '../../../core/constants/app_assets.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/constants/app_strings.dart';
import '../../../core/utils/responsive.dart';
import '../../../core/widgets/app_image.dart';
import '../../../core/widgets/section_container.dart';
import '../../../data/models/hotel_search_criteria.dart';
import 'home_app_bar.dart';
import 'hotel_search_panel.dart';

class HeroSection extends StatelessWidget {
  const HeroSection({
    super.key,
    required this.onSearch,
    required this.preferredLocationFocus,
  });

  final ValueChanged<HotelSearchCriteria> onSearch;
  final FocusNode preferredLocationFocus;

  /// Space below the search panel, leaving room for its shadow.
  static const double _bottomSpace = 60;

  /// Height of the light area behind the lower part of the search panel.
  static const double _overlap = _bottomSpace + 120;

  /// Keeps white text readable over the palm leaves and clouds.
  static const _textShadows = [
    Shadow(color: Color(0x99000000), blurRadius: 4, offset: Offset(0, 1)),
    Shadow(color: Color(0x80000000), blurRadius: 18),
  ];

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final titleStyle = context.isDesktop
        ? text.displayLarge
        : (context.isMobile ? text.displaySmall : text.displayMedium);
    final topInset = MediaQuery.paddingOf(context).top + HomeAppBar.height;

    return Stack(
      children: [
        const Positioned.fill(child: ColoredBox(color: AppColors.mist)),
        const Positioned.fill(
          bottom: _overlap,
          child: Stack(
            fit: StackFit.expand,
            children: [
              ColoredBox(color: AppColors.primary),
              AppImage(
                AppAssets.heroBackground,
                alignment: Alignment(0, -1),
                semanticLabel:
                    'Palm trees and sun loungers on a white sand beach',
              ),
            ],
          ),
        ),
        SectionContainer(
          padding: EdgeInsets.only(
            top: topInset + (context.isMobile ? 36 : 56),
            bottom: _bottomSpace,
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              _FadeUp(
                child: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 700),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Semantics(
                        header: true,
                        child: Text(
                          AppStrings.heroTitle,
                          style: titleStyle?.copyWith(
                            color: Colors.white,
                            shadows: _textShadows,
                          ),
                        ),
                      ),
                      const SizedBox(height: 20),
                      ConstrainedBox(
                        constraints: const BoxConstraints(maxWidth: 540),
                        child: Text(
                          AppStrings.heroSubtitle,
                          style: text.bodyLarge?.copyWith(
                            color: Colors.white,
                            shadows: _textShadows,
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
              SizedBox(height: context.isMobile ? 32 : 52),
              HotelSearchPanel(
                onSearch: onSearch,
                preferredLocationFocus: preferredLocationFocus,
              ),
            ],
          ),
        ),
      ],
    );
  }
}

/// One-off entrance for the headline; skipped when animations are disabled.
class _FadeUp extends StatelessWidget {
  const _FadeUp({required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) {
    if (MediaQuery.disableAnimationsOf(context)) return child;
    return TweenAnimationBuilder<double>(
      tween: Tween(begin: 0, end: 1),
      duration: const Duration(milliseconds: 700),
      curve: Curves.easeOutCubic,
      builder: (_, value, child) => Opacity(
        opacity: value,
        child: Transform.translate(
          offset: Offset(0, 24 * (1 - value)),
          child: child,
        ),
      ),
      child: child,
    );
  }
}
