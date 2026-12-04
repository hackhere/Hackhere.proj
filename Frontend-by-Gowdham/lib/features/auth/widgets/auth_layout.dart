import 'package:material_ui/material_ui.dart';

import '../../../app/theme.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/utils/responsive.dart';
import 'auth_photo_panel.dart';

/// Shared frame for the login and password pages: the beach photo beside the
/// form on desktop, above it on phones and tablets.
class AuthLayout extends StatefulWidget {
  const AuthLayout({super.key, required this.child});

  final Widget child;

  @override
  State<AuthLayout> createState() => _AuthLayoutState();
}

class _AuthLayoutState extends State<AuthLayout> {
  /// Moves the form between the two layouts without losing what was typed,
  /// for example when a tablet is rotated.
  final _formKey = GlobalKey();

  @override
  Widget build(BuildContext context) {
    final form = KeyedSubtree(key: _formKey, child: widget.child);

    // Desktop: photo on the left, form on the right.
    if (context.isDesktop) {
      return Scaffold(
        body: Row(
          children: [
            const Expanded(child: AuthPhotoPanel()),
            SizedBox(
              width: 560,
              child: Center(
                child: SingleChildScrollView(
                  padding: const EdgeInsets.all(64),
                  child: form,
                ),
              ),
            ),
          ],
        ),
      );
    }

    // Phones and tablets: photo band on top, form on a sheet below.
    final sheetPadding = context.isMobile ? 24.0 : 48.0;
    return Scaffold(
      body: SingleChildScrollView(
        child: Column(
          children: [
            SizedBox(
              height:
                  (context.isMobile ? 220 : 300) +
                  MediaQuery.paddingOf(context).top,
              child: const AuthPhotoPanel(compact: true),
            ),
            Transform.translate(
              // Pulls the sheet up over the photo's lower edge.
              offset: const Offset(0, -AppTheme.radiusLarge),
              child: Container(
                width: double.infinity,
                decoration: BoxDecoration(
                  color: context.colors.surface,
                  borderRadius: BorderRadius.vertical(
                    top: Radius.circular(AppTheme.radiusLarge),
                  ),
                ),
                padding: EdgeInsets.fromLTRB(
                  sheetPadding,
                  32,
                  sheetPadding,
                  24 + MediaQuery.paddingOf(context).bottom,
                ),
                child: Center(
                  child: ConstrainedBox(
                    constraints: const BoxConstraints(maxWidth: 440),
                    child: form,
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
