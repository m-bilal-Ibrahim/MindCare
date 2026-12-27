import 'package:flutter/material.dart';
import '../models/onboarding_data.dart';

class OnboardingProvider extends ChangeNotifier {
  OnboardingData data = OnboardingData();

  void setPhoto(String? path) {
    data.photoPath = path;
    notifyListeners();
  }

  void setFullName(String value) => data.fullName = value;

  void setGender(String value) {
    data.gender = value;
    notifyListeners();
  }

  void setEmail(String value) => data.email = value;

  void toggleMood(String mood) {
    if (data.selectedMoods.contains(mood)) {
      data.selectedMoods.remove(mood);
    } else {
      data.selectedMoods.add(mood);
    }
    notifyListeners();
  }

  void setIntensity(double value) {
    data.intensity = value;
    notifyListeners();
  }

  void setTherapistHistory(String value) {
    data.therapistHistory = value;
    notifyListeners();
  }

  void setOnMedication(bool value) {
    data.onMedication = value;
    notifyListeners();
  }

  void toggleConcern(String concern) {
    if (data.concerns.contains(concern)) {
      data.concerns.remove(concern);
    } else {
      data.concerns.add(concern);
    }
    notifyListeners();
  }

  /// Forgets the answers: once saved, and on sign-out.
  void reset() {
    data = OnboardingData();
    notifyListeners();
  }
}
