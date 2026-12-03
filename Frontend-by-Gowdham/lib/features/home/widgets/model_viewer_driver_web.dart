import 'package:web/web.dart' as web;
import 'package:webview_flutter/webview_flutter.dart';

/// Sends camera changes to the model viewer element in the page.
class ModelViewerDriver {
  ModelViewerDriver(this.elementId);

  static const _scriptId = 'model-viewer-script';

  final String elementId;

  /// Loads the 1 MB viewer library, which would slow the first page load if it
  /// were in index.html.
  void prepare() {
    if (web.document.getElementById(_scriptId) != null) return;
    web.document.head?.append(
      web.HTMLScriptElement()
        ..id = _scriptId
        ..type = 'module'
        ..src = 'assets/packages/model_viewer_plus/assets/model-viewer.min.js',
    );
  }

  /// Only used on Android and iOS.
  void attach(WebViewController controller) {}

  void update({required String cameraOrbit, required bool autoRotate}) {
    web.document.getElementById(elementId)
      ?..setAttribute('camera-orbit', cameraOrbit)
      ..toggleAttribute('auto-rotate', autoRotate);
  }
}
