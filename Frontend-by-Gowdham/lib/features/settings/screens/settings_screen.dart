import 'package:material_ui/material_ui.dart';

import '../../../app/routes.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/constants/app_strings.dart';
import '../../../core/widgets/app_page_scaffold.dart';
import '../../../core/widgets/custom_button.dart';
import '../../../data/models/app_user.dart';
import '../widgets/account_dialogs.dart';
import '../widgets/settings_section.dart';

/// Settings: theme, account and legal pages.
class SettingsScreen extends StatelessWidget {
  const SettingsScreen({
    super.key,
    required this.themeMode,
    required this.onThemeModeChanged,
    required this.user,
    required this.onLogIn,
    required this.onSignUp,
    required this.onSaveProfile,
    required this.onSendPasswordLink,
    required this.onLogOut,
    required this.onDeleteAccount,
    required this.onOpenPolicy,
    required this.navigation,
  });

  final ThemeMode themeMode;
  final ValueChanged<ThemeMode> onThemeModeChanged;

  /// Who is logged in, or null.
  final AppUser? user;
  final VoidCallback onLogIn;
  final VoidCallback onSignUp;
  final Future<void> Function({required String fullName, required String phone})
  onSaveProfile;

  /// Emails the user a link to set a new password.
  final Future<void> Function() onSendPasswordLink;
  final VoidCallback onLogOut;
  final Future<void> Function() onDeleteAccount;

  /// Called with "Terms of Service" or "Privacy Policy".
  final ValueChanged<String> onOpenPolicy;
  final AppNavigation navigation;

  void _tell(BuildContext context, String message) =>
      ScaffoldMessenger.of(context)
        ..hideCurrentSnackBar()
        ..showSnackBar(SnackBar(content: Text(message)));

  Future<void> _confirm(
    BuildContext context, {
    required String title,
    required String body,
    required String confirmLabel,
    required String action,
    required Future<void> Function() onConfirm,
    required String done,
    bool destructive = false,
  }) async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (_) => ConfirmActionDialog(
        title: title,
        body: body,
        confirmLabel: confirmLabel,
        action: action,
        onConfirm: onConfirm,
        destructive: destructive,
      ),
    );
    if (ok == true && context.mounted) _tell(context, done);
  }

  @override
  Widget build(BuildContext context) {
    final user = this.user;
    final text = Theme.of(context).textTheme;

    final appearance = SettingsSection(
      title: 'Appearance',
      children: [
        Padding(
          padding: const EdgeInsets.all(18),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text('Theme', style: text.titleSmall),
              const SizedBox(height: 4),
              Text(
                'System follows your device. Saved on this device.',
                style: text.bodySmall?.copyWith(
                  color: context.colors.textMuted,
                ),
              ),
              const SizedBox(height: 14),
              SegmentedButton<ThemeMode>(
                showSelectedIcon: false,
                segments: const [
                  ButtonSegment(value: ThemeMode.system, label: Text('System')),
                  ButtonSegment(value: ThemeMode.light, label: Text('Light')),
                  ButtonSegment(value: ThemeMode.dark, label: Text('Dark')),
                ],
                selected: {themeMode},
                onSelectionChanged: (modes) => onThemeModeChanged(modes.first),
              ),
            ],
          ),
        ),
      ],
    );

    final account = SettingsSection(
      title: 'Account',
      children: user == null
          ? [
              Padding(
                padding: const EdgeInsets.all(18),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Text(
                      'Log in to edit your profile, change your password or '
                      'delete your account.',
                      style: text.bodyMedium?.copyWith(
                        color: context.colors.textMuted,
                      ),
                    ),
                    const SizedBox(height: 16),
                    Wrap(
                      spacing: 12,
                      runSpacing: 12,
                      children: [
                        CustomButton(
                          label: 'Log in',
                          compact: true,
                          onPressed: onLogIn,
                        ),
                        OutlinedButton(
                          onPressed: onSignUp,
                          style: OutlinedButton.styleFrom(
                            minimumSize: const Size(0, 44),
                          ),
                          child: const Text('Create account'),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
            ]
          : [
              ListTile(
                contentPadding: const EdgeInsets.symmetric(
                  horizontal: 18,
                  vertical: 8,
                ),
                leading: CircleAvatar(
                  backgroundColor: context.colors.tint,
                  foregroundColor: context.colors.primary,
                  child: Text(user.firstName.characters.first.toUpperCase()),
                ),
                title: Text(user.fullName, style: text.titleSmall),
                subtitle: Text(
                  '${user.email}\n+91 ${user.phone}',
                  style: text.bodySmall?.copyWith(
                    color: context.colors.textMuted,
                  ),
                ),
              ),
              SettingsTile(
                icon: Icons.edit_outlined,
                title: 'Edit profile',
                subtitle: 'Name and phone number',
                onTap: () async {
                  final saved = await showDialog<bool>(
                    context: context,
                    builder: (_) =>
                        EditProfileDialog(user: user, onSave: onSaveProfile),
                  );
                  if (saved == true && context.mounted) {
                    _tell(context, 'Profile saved.');
                  }
                },
              ),
              SettingsTile(
                icon: Icons.lock_reset_rounded,
                title: 'Change password',
                subtitle: "We'll email you a link",
                onTap: () => _confirm(
                  context,
                  title: 'Change password?',
                  body:
                      "We'll send a link to ${user.email}. Open it to set a "
                      'new password.',
                  confirmLabel: 'Send link',
                  action: 'change your password',
                  onConfirm: onSendPasswordLink,
                  done: 'Link sent to ${user.email}.',
                ),
              ),
              SettingsTile(
                icon: Icons.logout_rounded,
                title: 'Log out',
                onTap: () {
                  onLogOut();
                  _tell(context, 'You are logged out.');
                },
              ),
              SettingsTile(
                icon: Icons.delete_outline_rounded,
                title: 'Delete account',
                subtitle: 'Removes your account and saved hotels for good',
                destructive: true,
                onTap: () => _confirm(
                  context,
                  title: 'Delete your account?',
                  body:
                      'Your profile, wishlist and notifications are removed '
                      'and you are logged out. This cannot be undone.',
                  confirmLabel: 'Delete account',
                  action: 'delete your account',
                  onConfirm: onDeleteAccount,
                  done: 'Your account was deleted.',
                  destructive: true,
                ),
              ),
            ],
    );

    final about = SettingsSection(
      title: 'Support and legal',
      children: [
        SettingsTile(
          icon: Icons.description_outlined,
          title: 'Terms of Service',
          onTap: () => onOpenPolicy('Terms of Service'),
        ),
        SettingsTile(
          icon: Icons.privacy_tip_outlined,
          title: 'Privacy Policy',
          onTap: () => onOpenPolicy('Privacy Policy'),
        ),
        SettingsTile(
          icon: Icons.code_rounded,
          title: 'Open-source licences',
          onTap: () => showLicensePage(
            context: context,
            applicationName: AppStrings.appName,
            applicationVersion: AppStrings.appVersion,
          ),
        ),
        SettingsTile(
          icon: Icons.info_outline_rounded,
          title: 'App version',
          trailing: Text(
            AppStrings.appVersion,
            style: text.bodyMedium?.copyWith(color: context.colors.textMuted),
          ),
        ),
      ],
    );

    return AppPageScaffold(
      title: 'Settings',
      route: AppRoutes.settings,
      navigation: navigation,
      body: PageColumn(
        children: [
          appearance,
          const SizedBox(height: 28),
          account,
          const SizedBox(height: 28),
          about,
        ],
      ),
    );
  }
}
