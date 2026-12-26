import 'package:flutter/material.dart';

/// Peer Talk choices (no backend yet). Circles live in CirclesProvider.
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
}
