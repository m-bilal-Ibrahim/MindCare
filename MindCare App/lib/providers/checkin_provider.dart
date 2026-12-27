import 'package:flutter/material.dart';
import '../core/services/api_client.dart';
import '../core/theme/app_colors.dart';
import '../models/checkin_data.dart';

class CheckinProvider extends ChangeNotifier {
  CheckinProvider([ApiClient? api]) : _api = api ?? ApiClient.instance;

  final ApiClient _api;

  // ----- Daily mood (Home), saved as today's check-in in /journals/ -----

  /// Best to worst: the backend's moods 5 to 1, with its wording, because the
  /// psychologist reads the same word the patient chose.
  static const List<DailyMoodOption> dailyMoods = [
    DailyMoodOption('great', 'Great', AppColors.dailyBright),
    DailyMoodOption('good', 'Good', AppColors.dailyOkay),
    DailyMoodOption('okay', 'Okay', AppColors.dailyLost),
    DailyMoodOption('low', 'Low', AppColors.dailyHeavy),
    DailyMoodOption('very_low', 'Very low', AppColors.dailyWobbly),
  ];

  static int _moodValue(String id) => 5 - dailyMoods.indexWhere((m) => m.id == id);

  String? selectedDailyMoodId;
  String? _savedMoodId;
  bool _savingMood = false;

  /// Bumped on sign-out, so an answer to the last patient's request is dropped.
  int _session = 0;

  bool get dailyMoodSaved => selectedDailyMoodId != null && selectedDailyMoodId == _savedMoodId;

  Future<Map<String, dynamic>?> _todaysCheckIn() async =>
      (await _api.get('/journals/check-ins/today/') as Map<String, dynamic>)['check_in'] as Map<String, dynamic>?;

  /// Shows the mood already chosen today. Quiet on failure: the patient can
  /// still pick one, and saving reports its own errors.
  Future<void> loadDailyMood() async {
    final session = _session;
    try {
      final today = await _todaysCheckIn();
      if (session != _session || _savingMood) return;
      final mood = today?['mood'] as int?;
      selectedDailyMoodId = _savedMoodId = mood == null ? null : dailyMoods[5 - mood].id;
      notifyListeners();
    } on ApiException catch (_) {}
  }

  /// Saves today's mood, replacing an earlier choice. Returns null on success
  /// or what to tell the patient; the last saved mood is then shown again.
  Future<String?> selectDailyMood(String id) async {
    selectedDailyMoodId = id;
    notifyListeners();
    if (_savingMood) return null; // the running save picks up the new choice
    _savingMood = true;
    final session = _session;
    try {
      while (selectedDailyMoodId != _savedMoodId) {
        final wanted = selectedDailyMoodId!;
        final body = {'mood': _moodValue(wanted)};
        // Asked each time: past midnight today's check-in is a new one.
        final today = await _todaysCheckIn();
        if (session != _session) return null;
        if (today == null) {
          await _api.post('/journals/check-ins/', body);
        } else if (today['mood'] != body['mood']) {
          await _api.patch('/journals/check-ins/${today['id']}/', body);
        }
        if (session != _session) return null;
        _savedMoodId = wanted;
      }
      return null;
    } on ApiException catch (e) {
      if (session != _session) return null;
      selectedDailyMoodId = _savedMoodId;
      return e.message;
    } finally {
      if (session == _session) {
        _savingMood = false;
        notifyListeners();
      }
    }
  }

  /// Forgets the patient on sign-out.
  void reset() {
    _session++;
    _savingMood = false;
    selectedDailyMoodId = _savedMoodId = null;
    clearReadings();
  }

  // ----- Vitals -----
  // Built only from real sensor readings fed in through [addReading] /
  // [addReadings]. With no readings, [vitals] is null and screens show an
  // empty state instead of made-up numbers.

  /// How many recent readings the trend graphs and the calm strip show.
  static const int trendWindow = 12;

  // Adult resting upper limits. A reading at or above either one counts as
  // "activated". Replace with a per-user baseline or the AI model's output
  // once the backend provides one.
  static const int activatedHeartRate = 100;
  static const int activatedBreathingRate = 20;

  final List<VitalReading> _readings = [];

  List<VitalReading> get readings => List.unmodifiable(_readings);

  void addReading(VitalReading reading) => addReadings([reading]);

  void addReadings(Iterable<VitalReading> readings) {
    _readings
      ..addAll(readings)
      ..sort((a, b) => a.at.compareTo(b.at));
    // Keep a little more than the graphs need so the window stays full.
    if (_readings.length > trendWindow * 4) {
      _readings.removeRange(0, _readings.length - trendWindow * 4);
    }
    notifyListeners();
  }

  void clearReadings() {
    _readings.clear();
    notifyListeners();
  }

  static NervousSystemState classify(VitalReading r) =>
      r.heartRate >= activatedHeartRate || r.breathingRate >= activatedBreathingRate
          ? NervousSystemState.activated
          : NervousSystemState.calm;

  List<VitalReading> get _recent =>
      _readings.length <= trendWindow ? _readings : _readings.sublist(_readings.length - trendWindow);

  VitalsSnapshot? get vitals {
    if (_readings.isEmpty) return null;
    final recent = _recent;
    final latest = recent.last;
    // Steps are a running daily total, so only today's readings belong in the graph.
    final now = DateTime.now();
    final todaySteps = recent
        .where((r) => r.steps != null && r.at.year == now.year && r.at.month == now.month && r.at.day == now.day)
        .map((r) => r.steps!.toDouble())
        .toList();
    return VitalsSnapshot(
      heartRate: latest.heartRate,
      breathingRate: latest.breathingRate,
      steps: todaySteps.isEmpty ? null : todaySteps.last.round(),
      heartTrend: recent.map((r) => r.heartRate.toDouble()).toList(),
      breathingTrend: recent.map((r) => r.breathingRate.toDouble()).toList(),
      stepsTrend: todaySteps,
      state: classify(latest),
    );
  }

  List<NervousSystemState> get calmActivated => _recent.map(classify).toList();

  /// A gap longer than this between readings isn't counted as calm time,
  /// since we don't know what happened while the sensor was off.
  static const Duration _maxReadingGap = Duration(minutes: 15);

  /// Calm time today from sensor readings: each calm reading counts until
  /// the next one (capped), plus the share of today's readings that were
  /// calm. Null when there are no readings today.
  ({Duration calm, double share})? get calmToday {
    final now = DateTime.now();
    final today = _readings.where((r) => r.at.year == now.year && r.at.month == now.month && r.at.day == now.day).toList();
    if (today.isEmpty) return null;
    var calm = Duration.zero;
    for (var i = 0; i < today.length; i++) {
      if (classify(today[i]) != NervousSystemState.calm) continue;
      final next = i + 1 < today.length ? today[i + 1].at : now;
      final gap = next.difference(today[i].at);
      calm += gap > _maxReadingGap ? _maxReadingGap : gap;
    }
    final calmCount = today.where((r) => classify(r) == NervousSystemState.calm).length;
    return (calm: calm, share: calmCount / today.length);
  }

  // ----- Progress -----
  // Built from the patient's own check-ins once the backend stores them.
  int streakDays = 0;
  double? avgMood;
  double? avgMoodDelta;

  String moodRange = '30d';

  /// Mood values from 0 (heavy) to 1 (bright) per range, with axis labels.
  Map<String, List<double>> _moodSeries = const {};
  Map<String, List<String>> _moodLabels = const {};

  List<double> get moodTimeline => _moodSeries[moodRange] ?? const [];
  List<String> get moodTimelineLabels => _moodLabels[moodRange] ?? const [];

  void setMoodRange(String range) {
    moodRange = range;
    notifyListeners();
  }

  void setProgress({
    required int streak,
    double? average,
    double? averageDelta,
    Map<String, List<double>> series = const {},
    Map<String, List<String>> labels = const {},
    List<ProgressInsight> newInsights = const [],
  }) {
    streakDays = streak;
    avgMood = average;
    avgMoodDelta = averageDelta;
    _moodSeries = series;
    _moodLabels = labels;
    insights = newInsights;
    notifyListeners();
  }

  /// Patterns found in the patient's data (therapist-approved).
  List<ProgressInsight> insights = const [];
}
