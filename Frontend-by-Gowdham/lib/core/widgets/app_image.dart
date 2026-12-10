import 'package:material_ui/material_ui.dart';

import '../constants/app_colors.dart';

/// Shows a bundled asset or an http(s) image, with a placeholder on failure.
class AppImage extends StatelessWidget {
  const AppImage(
    this.source, {
    super.key,
    this.alignment = Alignment.center,
    this.semanticLabel,
  });

  final String source;
  final Alignment alignment;

  /// Leave null for decorative images.
  final String? semanticLabel;

  static ImageProvider provider(String source) =>
      source.startsWith('http') ? NetworkImage(source) : AssetImage(source);

  @override
  Widget build(BuildContext context) {
    return Image(
      image: provider(source),
      fit: BoxFit.cover,
      alignment: alignment,
      semanticLabel: semanticLabel,
      excludeFromSemantics: semanticLabel == null,
      filterQuality: FilterQuality.medium,
      errorBuilder: (_, _, _) => ColoredBox(
        color: context.colors.tint,
        child: Center(
          child: Icon(
            Icons.hotel_rounded,
            size: 40,
            color: context.colors.primary,
          ),
        ),
      ),
    );
  }
}
