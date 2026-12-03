import 'package:flutter/material.dart';
import '../models/hospital_data.dart';

/// Peer Talk and SOS hospitals. Circles live in CirclesProvider.
class CommunityProvider extends ChangeNotifier {
  // ----- Peer talk request -----
  static const List<String> feelingOptions = ['Lonely', 'Anxious', 'Low', 'Overwhelmed'];
  String? selectedFeeling;

  void selectFeeling(String feeling) {
    selectedFeeling = feeling;
    notifyListeners();
  }

  static const List<String> topicOptions = [
    'Anxiety', 'Loneliness', 'Family', 'Work', 'Relationship', 'Grief', 'Faith', 'Other',
  ];
  Set<String> selectedTopics = {};

  void toggleTopic(String topic) {
    if (selectedTopics.contains(topic)) {
      selectedTopics.remove(topic);
    } else {
      selectedTopics.add(topic);
    }
    notifyListeners();
  }

  String noteText = '';
  void setNoteText(String text) => noteText = text;

  bool postingRequest = false;

  Future<void> postPeerTalkRequest() async {
    postingRequest = true;
    notifyListeners();
    // The backend request that matches a peer listener goes here.
    await Future.delayed(const Duration(milliseconds: 300));
    postingRequest = false;
    notifyListeners();
  }

  // ----- SOS -----
  /// Hospitals near the patient's location, closest first, from the backend.
  List<Hospital> nearbyHospitals = const [];

  void setNearbyHospitals(List<Hospital> hospitals) {
    nearbyHospitals = hospitals;
    notifyListeners();
  }
}
