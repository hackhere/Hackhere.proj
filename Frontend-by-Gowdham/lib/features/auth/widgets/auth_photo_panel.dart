import 'package:material_ui/material_ui.dart';

import '../../../app/theme.dart';
import '../../../core/constants/app_assets.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/constants/app_strings.dart';
import '../../../core/widgets/app_image.dart';
import '../../../core/widgets/app_logo.dart';

/// Beach photo with the logo, beside or above the login form.
class AuthPhotoPanel extends StatelessWidget {
  const AuthPhotoPanel({super.key, this.compact = false});

  /// Logo only, for the band above the form on phones and tablets.
  final bool compact;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Stack(
      fit: StackFit.expand,
      children: [
        ColoredBox(color: context.colors.primaryFill),
        const AppImage(AppAssets.heroBackground, alignment: Alignment(0, -1)),
        SafeArea(
          bottom: false,
          child: Padding(
            padding: EdgeInsets.all(compact ? 24 : 56),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const AppLogo(onDark: true),
                if (!compact) ...[
                  const Spacer(),
                  ConstrainedBox(
                    constraints: const BoxConstraints(maxWidth: 520),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          AppStrings.loginPhotoTitle,
                          style: text.displaySmall?.copyWith(
                            color: Colors.white,
                            shadows: AppTheme.photoTextShadows,
                          ),
                        ),
                        const SizedBox(height: 16),
                        Text(
                          AppStrings.loginPhotoSubtitle,
                          style: text.bodyLarge?.copyWith(
                            color: Colors.white,
                            shadows: AppTheme.photoTextShadows,
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ],
            ),
          ),
        ),
      ],
    );
  }
}
