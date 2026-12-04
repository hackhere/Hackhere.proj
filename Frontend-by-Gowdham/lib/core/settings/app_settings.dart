import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Choices that belong to this device, not the account: kept on the device
/// (browser storage on the web) so they survive a restart.
class AppSettings extends ChangeNotifier {
  AppSettings({this._themeMode = ThemeMode.system, this._prefs});

  static const _themeKey = 'themeMode';

  /// Reads the saved settings. If storage isn't available, starts with the
  /// defaults and keeps changes for this visit only.
  static Future<AppSettings> load() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final saved = ThemeMode.values.asNameMap()[prefs.getString(_themeKey)];
      return AppSettings(themeMode: saved ?? ThemeMode.system, prefs: prefs);
    } catch (_) {
      return AppSettings();
    }
  }

  final SharedPreferences? _prefs;
  ThemeMode _themeMode;

  /// Light, dark, or follow the device.
  ThemeMode get themeMode => _themeMode;

  Future<void> setThemeMode(ThemeMode mode) async {
    if (mode == _themeMode) return;
    _themeMode = mode;
    notifyListeners();
    try {
      await _prefs?.setString(_themeKey, mode.name);
    } catch (_) {
      // Still applied for this visit.
    }
  }
}
