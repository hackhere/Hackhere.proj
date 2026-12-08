import 'package:material_ui/material_ui.dart';

import '../api/api_exception.dart';

/// Shows [builder] unless [future] fails with [ApiException.notSupported]:
/// for parts of a page whose endpoint isn't in the API contract yet. While
/// [future] loads, and after any other result, it shows [builder], which
/// handles its own loading and errors.
class WhenSupported<T> extends StatelessWidget {
  const WhenSupported({super.key, required this.future, required this.builder});

  final Future<T> future;
  final WidgetBuilder builder;

  @override
  Widget build(BuildContext context) {
    return FutureBuilder(
      future: future,
      builder: (context, snapshot) {
        final error = snapshot.error;
        if (error is ApiException && error.isNotSupported) {
          return const SizedBox.shrink();
        }
        return builder(context);
      },
    );
  }
}
