import 'package:material_ui/material_ui.dart';

import '../constants/app_colors.dart';

/// Says plainly that a page shows sample data because no backend is set
/// (`API_BASE_URL`). Shown only in that case.
class SampleDataNotice extends StatelessWidget {
  const SampleDataNotice({
    super.key,
    this.message = "Sample data: the backend isn't connected.",
  });

  final String message;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
      decoration: BoxDecoration(
        color: context.colors.notice,
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: context.colors.noticeLine),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(Icons.info_outline_rounded, size: 18, color: context.colors.ink),
          const SizedBox(width: 8),
          Flexible(
            child: Text(message, style: Theme.of(context).textTheme.bodySmall),
          ),
        ],
      ),
    );
  }
}
