import 'package:flutter/material.dart';
import '../core/security/secure_storage_service.dart';
import '../models/settings_data.dart';

class SettingsProvider extends ChangeNotifier {
  // ----- Wearables -----
  /// The paired sensor, reported by the sensor integration. Null when no
  /// device has been paired.
  WearableDevice? wearable;

  void setWearable(WearableDevice? device) {
    wearable = device;
    notifyListeners();
  }

  Future<void> disconnectWearable() async {
    final d = wearable;
    if (d == null) return;
    wearable = WearableDevice(name: d.name, model: d.model, batteryPercent: d.batteryPercent, lastSynced: d.lastSynced, connected: false);
    notifyListeners();
  }

  // ----- Appearance -----
  /// 0 = Small, 1 = Default, 2 = Large. Applied app-wide via
  /// MediaQuery.textScaler in main.dart, so this genuinely resizes
  /// all text in the app, not just a preview.
  int textSizeIndex = 1;

  /// The size picked last time, read when the app starts.
  Future<void> loadTextSize() async {
    try {
      final saved = await SecureStorageService.instance.getTextSize();
      if (saved == null || saved < 0 || saved >= textSizeScales.length) return;
      textSizeIndex = saved;
      notifyListeners();
    } catch (_) {
      // Unreadable storage: the default size.
    }
  }

  static const List<String> textSizeLabels = ['Small', 'Default', 'Large'];
  static const List<double> textSizeScales = [0.9, 1.0, 1.15];

  double get textScale => textSizeScales[textSizeIndex];

  void setTextSizeIndex(int index) {
    textSizeIndex = index;
    notifyListeners();
    SecureStorageService.instance.setTextSize(index).ignore();
  }

  /// Dark mode isn't built yet — this is tracked honestly rather than
  /// silently doing nothing when toggled.
  bool darkModeRequested = false;

  void setDarkModeRequested(bool value) {
    darkModeRequested = value;
    notifyListeners();
  }
}