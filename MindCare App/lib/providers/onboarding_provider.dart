import 'package:flutter/material.dart';
import '../models/onboarding_data.dart';

class OnboardingProvider extends ChangeNotifier {
  final OnboardingData data = OnboardingData();

  void setPhoto(String? path) {
    data.photoPath = path;
    notifyListeners();
  }

  void setFullName(String value) => data.fullName = value;

  void setDateOfBirth(DateTime date) {
    data.dateOfBirth = date;
    notifyListeners();
  }

  void setGender(String value) {
    data.gender = value;
    notifyListeners();
  }

  void setEmail(String value) => data.email = value;
  void setPhone(String value) => data.phone = value;
  void setCnic(String value) => data.cnic = value;
  void setPassword(String value) => data.password = value;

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
}
