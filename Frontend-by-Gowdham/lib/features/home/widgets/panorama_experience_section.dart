import 'package:material_ui/material_ui.dart';

import '../../../core/constants/app_assets.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/constants/app_strings.dart';
import '../../../core/utils/responsive.dart';
import '../../../core/widgets/equal_height_grid.dart';
import '../../../core/widgets/lazy_mount.dart';
import '../../../core/widgets/section_container.dart';
import '../../../core/widgets/section_heading.dart';
import 'panorama_viewer.dart';

class PanoramaExperienceSection extends StatelessWidget {
  const PanoramaExperienceSection({super.key});

  static const _highlights = [
    (
      Icons.panorama_horizontal_outlined,
      'Interactive panoramic views',
      'Drag to look around in every direction.',
    ),
    (
      Icons.center_focus_strong_outlined,
      'Explore every corner',
      'Check the desk, the window and the view.',
    ),
    (
      Icons.space_dashboard_outlined,
      'Experience room layouts virtually',
      'See how the space fits together before you arrive.',
    ),
  ];

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    const heading = SectionHeading(
      title: AppStrings.panoramaTitle,
      description: AppStrings.panoramaDescription,
    );

    return SectionContainer(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          heading,
          SizedBox(height: context.isMobile ? 28 : 44),
          AspectRatio(
            aspectRatio: context.isMobile ? 1 : 2.1,
            child: LazyMount(
              builder: (_) => PanoramaViewer(
                image: const AssetImage(AppAssets.hotelRoomPanorama),
                semanticLabel: '360-degree view of a hotel room',
                // Opens on the bed.
                initialYaw: 85,
                initialPitch: -8,
                horizontalFieldOfView: context.isMobile ? 75 : 100,
              ),
            ),
          ),
          const SizedBox(height: 36),
          Text(
            'Rooms are captured as 360-degree panoramas, so you can stand in '
            'the middle and look wherever you like.',
            style: text.titleMedium,
          ),
          const SizedBox(height: 28),
          EqualHeightGrid(
            columns: context.isMobile ? 1 : 3,
            spacing: 28,
            children: [
              for (final (icon, title, description) in _highlights)
                Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Icon(icon, size: 28, color: AppColors.accent),
                    const SizedBox(width: 14),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(title, style: text.titleMedium),
                          const SizedBox(height: 4),
                          Text(
                            description,
                            style: text.bodySmall?.copyWith(
                              color: AppColors.textMuted,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
            ],
          ),
        ],
      ),
    );
  }
}
