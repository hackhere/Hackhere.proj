import 'package:material_ui/material_ui.dart';

/// Builds its child once it is within half a window height of being visible.
///
/// Keeps heavy content far down the page from slowing the first load. The parent
/// must give it a size, so nothing moves when the child appears.
class LazyMount extends StatefulWidget {
  const LazyMount({super.key, required this.builder});

  final WidgetBuilder builder;

  @override
  State<LazyMount> createState() => _LazyMountState();
}

class _LazyMountState extends State<LazyMount> {
  ScrollPosition? _position;
  bool _mountChild = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_mountChild) return;
    // Also runs this method again when the window is resized.
    MediaQuery.sizeOf(context);
    _position?.removeListener(_check);
    _position = Scrollable.maybeOf(context)?.position?..addListener(_check);
    WidgetsBinding.instance.addPostFrameCallback((_) => _check());
  }

  @override
  void dispose() {
    _position?.removeListener(_check);
    super.dispose();
  }

  void _check() {
    if (!mounted || _mountChild) return;
    final box = context.findRenderObject() as RenderBox?;
    if (box == null || !box.hasSize) return;
    final windowHeight = MediaQuery.sizeOf(context).height;
    final top = box.localToGlobal(Offset.zero).dy;
    if (top > windowHeight * 1.5 || top + box.size.height < -windowHeight / 2) {
      return;
    }
    _position?.removeListener(_check);
    setState(() => _mountChild = true);
  }

  @override
  Widget build(BuildContext context) =>
      _mountChild ? widget.builder(context) : const SizedBox.expand();
}
