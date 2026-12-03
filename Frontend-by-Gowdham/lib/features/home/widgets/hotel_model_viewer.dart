import 'package:flutter/foundation.dart';
import 'package:material_ui/material_ui.dart';
import 'package:model_viewer_plus/model_viewer_plus.dart';

import '../../../app/theme.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/widgets/lazy_mount.dart';
import 'model_viewer_driver_io.dart'
    if (dart.library.js_interop) 'model_viewer_driver_web.dart';

/// Camera behaviours offered next to the 3D model.
enum ModelViewMode { rotate, zoom, explore }

/// Interactive GLB model.
///
/// Flutter handles the gestures instead of the embedded viewer, so a sideways
/// drag turns the model while vertical swipes and the mouse wheel keep
/// scrolling the page.
class HotelModelViewer extends StatefulWidget {
  const HotelModelViewer({
    super.key,
    required this.modelAsset,
    required this.mode,
    required this.semanticLabel,
  });

  final String modelAsset;
  final ModelViewMode mode;
  final String semanticLabel;

  /// Widget tests have no web view, so they switch the embedded viewer off.
  @visibleForTesting
  static bool debugDisableViewer = false;

  @override
  State<HotelModelViewer> createState() => _HotelModelViewerState();
}

class _HotelModelViewerState extends State<HotelModelViewer> {
  static const _elementId = 'homepage-hotel-model';
  static const _degreesPerPixel = 0.4;

  final _driver = ModelViewerDriver(_elementId);

  /// Horizontal camera angle in degrees.
  double _theta = -35;

  String get _cameraOrbit {
    final (phi, radius) = switch (widget.mode) {
      ModelViewMode.rotate => (68, 90),
      ModelViewMode.zoom => (72, 55),
      ModelViewMode.explore => (28, 94),
    };
    return '${_theta.toStringAsFixed(1)}deg ${phi}deg $radius%';
  }

  bool get _autoRotate =>
      widget.mode == ModelViewMode.rotate &&
      !MediaQuery.disableAnimationsOf(context);

  @override
  void didUpdateWidget(HotelModelViewer oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.mode != widget.mode) {
      _applyMode();
    }
  }

  void _applyMode() =>
      _driver.update(cameraOrbit: _cameraOrbit, autoRotate: _autoRotate);

  void _onDrag(DragUpdateDetails details) {
    _theta -= details.delta.dx * _degreesPerPixel;
    _driver.update(cameraOrbit: _cameraOrbit, autoRotate: false);
  }

  @override
  Widget build(BuildContext context) {
    return Semantics(
      image: true,
      label: widget.semanticLabel,
      child: Container(
        decoration: BoxDecoration(
          color: AppColors.primaryRaised,
          borderRadius: BorderRadius.circular(AppTheme.radiusLarge),
        ),
        clipBehavior: Clip.antiAlias,
        child: MouseRegion(
          cursor: SystemMouseCursors.grab,
          child: GestureDetector(
            behavior: HitTestBehavior.opaque,
            onHorizontalDragUpdate: _onDrag,
            onHorizontalDragEnd: (_) => _applyMode(),
            child: HotelModelViewer.debugDisableViewer
                ? const SizedBox.expand()
                : IgnorePointer(
                    child: LazyMount(
                      builder: (_) {
                        _driver.prepare();
                        return ModelViewer(
                          id: _elementId,
                          // Web needs the served URL, other platforms the asset key.
                          src: kIsWeb
                              ? 'assets/${widget.modelAsset}'
                              : widget.modelAsset,
                          alt: widget.semanticLabel,
                          cameraControls: false,
                          cameraOrbit: _cameraOrbit,
                          minCameraOrbit: 'auto auto 30%',
                          autoRotate: _autoRotate,
                          autoRotateDelay: 0,
                          rotationPerSecond: '14deg',
                          interactionPrompt: InteractionPrompt.none,
                          shadowIntensity: 0.6,
                          // The loading bar uses AppColors.accentLight.
                          relatedCss:
                              '#$_elementId { --progress-bar-color: #90CAF9; } '
                              '#$_elementId, #$_elementId * '
                              '{ pointer-events: none; }',
                          debugLogging: false,
                          onWebViewCreated: _driver.attach,
                        );
                      },
                    ),
                  ),
          ),
        ),
      ),
    );
  }
}
