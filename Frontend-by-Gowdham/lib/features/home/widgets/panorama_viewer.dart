import 'dart:math' as math;
import 'dart:typed_data';
import 'dart:ui' as ui;

import 'package:flutter/gestures.dart';
import 'package:material_ui/material_ui.dart';

import '../../../app/theme.dart';
import '../../../core/constants/app_colors.dart';

/// Where the viewer is looking, in radians.
typedef _View = ({double yaw, double pitch});

/// Drag-to-look viewer for a 2:1 equirectangular (360°) photo.
///
/// A mouse can drag in any direction. A touch must start sideways, after which
/// it can look up and down too, so vertical swipes keep scrolling the page.
class PanoramaViewer extends StatefulWidget {
  const PanoramaViewer({
    super.key,
    required this.image,
    required this.semanticLabel,
    this.initialYaw = 0,
    this.initialPitch = 0,
    this.horizontalFieldOfView = 90,
  });

  final ImageProvider image;
  final String semanticLabel;

  /// Degrees to the right of the photo's centre.
  final double initialYaw;

  /// Degrees above the horizon.
  final double initialPitch;

  /// Degrees visible from the left edge to the right edge.
  final double horizontalFieldOfView;

  @override
  State<PanoramaViewer> createState() => _PanoramaViewerState();
}

class _PanoramaViewerState extends State<PanoramaViewer> {
  static const _maxPitch = 70 * math.pi / 180;

  late final ValueNotifier<_View> _view = ValueNotifier((
    yaw: widget.initialYaw * math.pi / 180,
    pitch: widget.initialPitch * math.pi / 180,
  ));
  ImageStream? _stream;
  late final ImageStreamListener _listener = ImageStreamListener(
    _onImage,
    onError: (_, _) {
      if (mounted) setState(() => _failed = true);
    },
  );
  ImageInfo? _image;
  bool _failed = false;
  bool _looking = false;
  bool _hasLooked = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _resolveImage();
  }

  @override
  void didUpdateWidget(PanoramaViewer oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.image != widget.image) _resolveImage();
  }

  @override
  void dispose() {
    _stream?.removeListener(_listener);
    _image?.dispose();
    _view.dispose();
    super.dispose();
  }

  void _resolveImage() {
    final stream = widget.image.resolve(createLocalImageConfiguration(context));
    if (stream.key == _stream?.key) return;
    _stream?.removeListener(_listener);
    _stream = stream..addListener(_listener);
  }

  void _onImage(ImageInfo image, bool _) {
    setState(() {
      _image?.dispose();
      _image = image;
      _failed = false;
    });
  }

  void _startLooking() => setState(() {
    _looking = true;
    _hasLooked = true;
  });

  void _stopLooking() {
    if (_looking) setState(() => _looking = false);
  }

  void _onPointerMove(PointerMoveEvent event, double focalLength) {
    if (!_looking) return;
    final view = _view.value;
    _view.value = (
      yaw: view.yaw - event.delta.dx / focalLength,
      pitch: (view.pitch + event.delta.dy / focalLength).clamp(
        -_maxPitch,
        _maxPitch,
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final image = _image;
    return Semantics(
      image: true,
      label: widget.semanticLabel,
      child: ClipRRect(
        borderRadius: BorderRadius.circular(AppTheme.radiusLarge),
        child: ColoredBox(
          color: AppColors.tint,
          child: image == null
              ? Center(
                  child: _failed
                      ? const Icon(
                          Icons.vrpano_outlined,
                          size: 48,
                          color: AppColors.primary,
                        )
                      : null,
                )
              : LayoutBuilder(
                  builder: (_, constraints) =>
                      _buildViewer(image.image, constraints.maxWidth),
                ),
        ),
      ),
    );
  }

  Widget _buildViewer(ui.Image image, double width) {
    final halfAngle = widget.horizontalFieldOfView * math.pi / 360;
    final focalLength = width / 2 / math.tan(halfAngle);

    return MouseRegion(
      cursor: _looking ? SystemMouseCursors.grabbing : SystemMouseCursors.grab,
      child: Listener(
        onPointerDown: (event) {
          if (event.kind == PointerDeviceKind.mouse) _startLooking();
        },
        onPointerMove: (event) => _onPointerMove(event, focalLength),
        onPointerUp: (_) => _stopLooking(),
        onPointerCancel: (_) => _stopLooking(),
        child: RawGestureDetector(
          behavior: HitTestBehavior.opaque,
          gestures: {
            // Keeps mouse drags from scrolling the page.
            EagerGestureRecognizer:
                GestureRecognizerFactoryWithHandlers<EagerGestureRecognizer>(
                  () => EagerGestureRecognizer(
                    supportedDevices: {PointerDeviceKind.mouse},
                  ),
                  (_) {},
                ),
            HorizontalDragGestureRecognizer:
                GestureRecognizerFactoryWithHandlers<
                  HorizontalDragGestureRecognizer
                >(
                  () => HorizontalDragGestureRecognizer(
                    supportedDevices: {
                      PointerDeviceKind.touch,
                      PointerDeviceKind.stylus,
                    },
                  ),
                  (recognizer) => recognizer.onStart = (_) => _startLooking(),
                ),
          },
          child: Stack(
            fit: StackFit.expand,
            children: [
              CustomPaint(painter: _PanoramaPainter(image, _view, focalLength)),
              Positioned(
                left: 0,
                right: 0,
                bottom: 16,
                child: AnimatedOpacity(
                  opacity: _hasLooked ? 0 : 1,
                  duration: const Duration(milliseconds: 300),
                  child: const Center(child: _DragHint()),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _DragHint extends StatelessWidget {
  const _DragHint();

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 10),
      decoration: const ShapeDecoration(
        color: AppColors.primary,
        shape: StadiumBorder(),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          const Icon(Icons.threesixty_rounded, size: 20, color: Colors.white),
          const SizedBox(width: 8),
          Text(
            'Drag to look around',
            style: Theme.of(context).textTheme.labelMedium
                ?.copyWith(color: Colors.white),
          ),
        ],
      ),
    );
  }
}

/// Draws the photo on the inside of a sphere, seen from its centre.
class _PanoramaPainter extends CustomPainter {
  _PanoramaPainter(this.image, this.view, this.focalLength)
    : super(repaint: view);

  final ui.Image image;
  final ValueNotifier<_View> view;
  final double focalLength;

  static const _columns = 96;
  static const _rows = 48;
  static const _vertexCount = (_columns + 1) * (_rows + 1);

  /// Closest depth that is drawn; anything nearer is beside or behind us.
  static const _near = 0.05;

  @override
  void paint(Canvas canvas, Size size) {
    final (:yaw, :pitch) = view.value;
    final sinPitch = math.sin(pitch), cosPitch = math.cos(pitch);
    final positions = Float32List(_vertexCount * 2);
    final texture = Float32List(_vertexCount * 2);
    final depths = Float32List(_vertexCount);

    var vertex = 0;
    for (var row = 0; row <= _rows; row++) {
      final latitude = (0.5 - row / _rows) * math.pi;
      final y = math.sin(latitude), ring = math.cos(latitude);
      for (var column = 0; column <= _columns; column++, vertex++) {
        final longitude = (column / _columns - 0.5) * 2 * math.pi - yaw;
        final x = ring * math.sin(longitude);
        final z = ring * math.cos(longitude);
        final depth = y * sinPitch + z * cosPitch;
        depths[vertex] = depth;
        if (depth > _near) {
          final scale = focalLength / depth;
          positions[vertex * 2] = size.width / 2 + x * scale;
          positions[vertex * 2 + 1] =
              size.height / 2 - (y * cosPitch - z * sinPitch) * scale;
        }
        texture[vertex * 2] = column / _columns * image.width;
        texture[vertex * 2 + 1] = row / _rows * image.height;
      }
    }

    final indices = <int>[];
    void addTriangle(int a, int b, int c) {
      if (depths[a] > _near && depths[b] > _near && depths[c] > _near) {
        indices.addAll([a, b, c]);
      }
    }

    for (var row = 0; row < _rows; row++) {
      for (var column = 0; column < _columns; column++) {
        final topLeft = row * (_columns + 1) + column;
        final bottomLeft = topLeft + _columns + 1;
        addTriangle(topLeft, topLeft + 1, bottomLeft);
        addTriangle(topLeft + 1, bottomLeft + 1, bottomLeft);
      }
    }

    final vertices = ui.Vertices.raw(
      ui.VertexMode.triangles,
      positions,
      textureCoordinates: texture,
      indices: Uint16List.fromList(indices),
    );
    final shader = ui.ImageShader(
      image,
      TileMode.repeated,
      TileMode.clamp,
      Matrix4.identity().storage,
      filterQuality: FilterQuality.medium,
    );
    canvas
      ..clipRect(Offset.zero & size)
      ..drawVertices(vertices, BlendMode.srcOver, Paint()..shader = shader);
    vertices.dispose();
    shader.dispose();
  }

  @override
  bool shouldRepaint(_PanoramaPainter oldDelegate) =>
      oldDelegate.image != image || oldDelegate.focalLength != focalLength;
}
