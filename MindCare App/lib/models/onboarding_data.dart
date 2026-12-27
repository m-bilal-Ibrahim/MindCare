import 'profile_data.dart';

/// Answers given during sign-up, kept in memory until they are saved to the
/// patient's account. Never logged: they are health information.
class OnboardingData {
  String? photoPath;
  String fullName = '';
  String gender = 'Woman';
  String email = '';

  // Null until the patient answers: a skipped question must not be saved as
  // if they had answered it.
  double? intensity;
  String? therapistHistory;
  bool? onMedication;

  Set<String> selectedMoods = {};
  Set<String> concerns = {};

  static const therapyOptions = ['Never', 'Yes, once or twice', 'In therapy now'];

  /// The step 3 topics that are one of the backend's specializations.
  static const _slugs = {
    'Anxiety': 'anxiety',
    'Depression': 'depression',
    'Sleep': 'sleep-issues',
    'Stress': 'stress-management',
    'Relationships': 'couples-relationship',
    'Grief': 'grief',
    'Trauma': 'trauma-ptsd',
    'Addiction': 'addiction-substance-use',
    'Family': 'family-therapy',
  };

  /// The answers as a mental health history, or null when everything was
  /// skipped. [options] are the backend's concerns; feelings and topics it
  /// has no field for go into the notes.
  MentalHealthHistory? toHistory(List<RefItem> options) {
    final matched = <RefItem>[];
    final other = <String>[];
    for (final c in concerns) {
      final option = options.where((o) => o.code == _slugs[c]);
      option.isEmpty ? other.add(c) : matched.add(option.first);
    }
    final notes = [
      if (selectedMoods.isNotEmpty) 'When I signed up I had been feeling: ${selectedMoods.join(', ')}.',
      if (intensity != null) 'It felt ${(intensity! * 10).round()} out of 10 heavy.',
      if (therapistHistory == therapyOptions.last) 'I was in therapy when I signed up.',
      if (other.isNotEmpty) 'Also on my mind: ${other.join(', ')}.',
    ].join(' ');
    if (matched.isEmpty && notes.isEmpty && therapistHistory == null && onMedication == null) return null;

    return MentalHealthHistory(
      concerns: matched,
      previousTherapy: switch (therapistHistory) {
        null => null,
        'Never' => HistoryAnswer.no,
        _ => HistoryAnswer.yes,
      },
      currentMedication: switch (onMedication) {
        null => null,
        true => HistoryAnswer.yes,
        false => HistoryAnswer.no,
      },
      notes: notes,
    );
  }
}
