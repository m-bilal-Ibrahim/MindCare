import 'package:flutter/material.dart';

/// MindCare Premium (Outings; the journal is free). There is no Premium payment on the
/// backend yet, so Premium is "coming soon" and nobody has it. When the
/// backend sends the patient's Premium state, call [setPremium].
class PremiumProvider extends ChangeNotifier {
  bool _isPremium = false;

  bool get isPremium => _isPremium;

  void setPremium(bool value) {
    _isPremium = value;
    notifyListeners();
  }
}
