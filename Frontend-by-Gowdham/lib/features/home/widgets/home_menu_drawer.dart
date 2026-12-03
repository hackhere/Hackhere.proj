import 'package:material_ui/material_ui.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/widgets/app_logo.dart';
import '../../../core/widgets/custom_button.dart';
import '../home_section.dart';

/// Navigation menu for phones and tablets.
class HomeMenuDrawer extends StatelessWidget {
  const HomeMenuDrawer({
    super.key,
    required this.activeSection,
    required this.onSectionSelected,
    required this.onBookings,
    required this.onLogin,
  });

  final HomeSection activeSection;
  final ValueChanged<HomeSection> onSectionSelected;
  final VoidCallback onBookings;
  final VoidCallback onLogin;

  @override
  Widget build(BuildContext context) {
    void closeThen(VoidCallback action) {
      Navigator.of(context).pop();
      action();
    }

    Widget item(String label, VoidCallback onTap, {bool active = false}) {
      return ListTile(
        title: Text(label, style: Theme.of(context).textTheme.titleMedium),
        selected: active,
        selectedColor: AppColors.primary,
        selectedTileColor: AppColors.tint,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
        onTap: () => closeThen(onTap),
      );
    }

    return Drawer(
      backgroundColor: AppColors.surface,
      child: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            Row(
              children: [
                const Padding(
                  padding: EdgeInsets.only(left: 12),
                  child: AppLogo(),
                ),
                const Spacer(),
                IconButton(
                  tooltip: 'Close menu',
                  onPressed: () => Navigator.of(context).pop(),
                  icon: const Icon(Icons.close_rounded),
                ),
              ],
            ),
            const SizedBox(height: 20),
            for (final section in HomeSection.navigationOrder)
              item(
                section.label,
                () => onSectionSelected(section),
                active: section == activeSection,
              ),
            item('My Bookings', onBookings),
            const SizedBox(height: 20),
            CustomButton(
              label: 'Login',
              icon: Icons.person_outline_rounded,
              expand: true,
              onPressed: () => closeThen(onLogin),
            ),
          ],
        ),
      ),
    );
  }
}
