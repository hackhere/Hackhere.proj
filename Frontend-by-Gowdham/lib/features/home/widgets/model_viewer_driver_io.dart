import 'dart:async';

import 'package:webview_flutter/webview_flutter.dart';

/// Sends camera changes to the model viewer inside the Android/iOS web view.
class ModelViewerDriver {
  ModelViewerDriver(this.elementId);

  final String elementId;
  WebViewController? _controller;

  /// Only needed on the web.
  void prepare() {}

  void attach(WebViewController controller) => _controller = controller;

  void update({required String cameraOrbit, required bool autoRotate}) {
    final script =
        "(() => { const m = document.getElementById('$elementId');"
        ' if (!m) return;'
        " m.setAttribute('camera-orbit', '$cameraOrbit');"
        " m.toggleAttribute('auto-rotate', $autoRotate); })()";
    unawaited(_controller?.runJavaScript(script));
  }
}
