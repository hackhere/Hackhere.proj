import 'package:material_ui/material_ui.dart';

import '../constants/app_colors.dart';

/// Shows a bundled asset or an http(s) image, with a placeholder on failure.
class AppImage extends StatelessWidget {
  const AppImage(
    this.source, {
    super.key,
    this.fit = BoxFit.cover,
    this.alignment = Alignment.center,
    this.semanticLabel,
  });

  final String source;
  final BoxFit fit;
  final Alignment alignment;

  /// Leave null for decorative images.
  final String? semanticLabel;

  @override
  Widget build(BuildContext context) {
    final ImageProvider provider;
    if (source.startsWith('http')) {
      provider = NetworkImage(source);
    } else {
      provider = AssetImage(source);
    }
    return Image(
      image: provider,
      fit: fit,
      alignment: alignment,
      semanticLabel: semanticLabel,
      excludeFromSemantics: semanticLabel == null,
      filterQuality: FilterQuality.medium,
      errorBuilder: (_, _, _) => const ColoredBox(
        color: AppColors.tint,
        child: Center(
          child: Icon(Icons.hotel_rounded, size: 40, color: AppColors.primary),
        ),
      ),
    );
  }
}
