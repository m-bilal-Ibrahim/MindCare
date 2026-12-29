import 'package:flutter/material.dart';
import '../core/services/api_client.dart';
import '../core/theme/app_colors.dart';
import '../core/utils/app_feedback.dart';
import '../models/checkin_data.dart';

class CheckinProvider extends ChangeNotifier {
  CheckinProvider([ApiClient? api]) : _api = api ?? ApiClient.instance;

  final ApiClient _api;

  // ----- Daily mood (Home) -----
  /// The backend's words (journals Mood), because psychologists read these.
  static const List<DailyMoodOption> dailyMoods = [
    DailyMoodOption('great', 'Great', AppColors.dailyBright),
    DailyMoodOption('good', 'Good', AppColors.dailyOkay),
    DailyMoodOption('okay', 'Okay', AppColors.dailyLost),
    DailyMoodOption('low', 'Low', AppColors.dailyHeavy),
    DailyMoodOption('very_low', 'Very low', AppColors.dailyWobbly),
  ];

  String? selectedDailyMoodId;
  int? _todayId;
  String? _savedMoodId;
  bool _savingMood = false;
  Future<String?> _moodSave = Future.value();
  int _moodTaps = 0;
  int _account = 0;

  /// Changes with every tap and save, so an answer the server gave before
  /// one can't undo it.
  int _moodVersion = 0;

  /// False until the first answer, so an empty page isn't shown as "no data".
  bool loaded = false;

  /// Why check-ins couldn't be loaded, if they couldn't.
  String? error;

  /// The backend's mood is 1 (very low) to 5 (great); [dailyMoods] is listed
  /// best first.
  static int moodValue(String id) => 5 - dailyMoods.indexWhere((m) => m.id == id);
  static String _moodId(int value) => moodFor(value).id;

  /// The swatch for a backend mood value (1 to 5).
  static DailyMoodOption moodFor(int value) => dailyMoods[(5 - value).clamp(0, 4)];

  /// Saves today's check-in as soon as it is tapped. Taps are saved one after
  /// the other and the last one wins. Returns null when it worked, otherwise
  /// the backend's message.
  Future<String?> selectDailyMood(String id) {
    if (selectedDailyMoodId == id) return _moodSave;
    selectedDailyMoodId = id;
    final tap = ++_moodTaps;
    _moodVersion++;
    notifyListeners();
    return _moodSave = _moodSave.then((_) => _saveMood(id, tap));
  }

  Future<String?> _saveMood(String id, int tap) async {
    if (tap != _moodTaps) return null; // tapped another one since
    final account = _account;
    _savingMood = true;
    try {
      final saved = await _sendMood({'mood': moodValue(id)});
      if (account != _account) return null; // signed out meanwhile
      _todayId = saved['id'] as int?;
      _savedMoodId = id;
      // The streak and charts follow; the check-in is already safe.
      if (tap == _moodTaps) Future(load).ignore();
      return null;
    } on ApiException catch (e) {
      if (tap != _moodTaps) return null;
      selectedDailyMoodId = _savedMoodId;
      notifyListeners();
      return e.fieldErrors.isEmpty ? e.message : e.fieldErrors.values.first;
    } finally {
      _savingMood = false;
      _moodVersion++;
    }
  }

  Future<Map<String, dynamic>> _sendMood(Map<String, dynamic> body) async {
    Future<Map<String, dynamic>> send(int? id) async =>
        (id == null ? await _api.post('/journals/check-ins/', body) : await _api.patch('/journals/check-ins/$id/', body)) as Map<String, dynamic>;
    final known = _todayId;
    try {
      return await send(known);
    } on ApiException catch (e) {
      if (e.statusCode != 400 && e.statusCode != 404) rethrow;
      // Already checked in today and not loaded yet, or the known one is
      // yesterday's: ask the server which one is today's.
      final today = await _api.get('/journals/check-ins/today/') as Map<String, dynamic>;
      final current = (today['check_in'] as Map<String, dynamic>?)?['id'] as int?;
      if (current == known) rethrow;
      return send(current);
    }
  }

  int? get todayCheckInId => _todayId;

  /// Today's check-in, the streak and the mood history.
  Future<void> load() async {
    final version = _moodVersion;
    try {
      final today = await _api.get('/journals/check-ins/today/') as Map<String, dynamic>;
      final checkIn = today['check_in'];
      if (version == _moodVersion && !_savingMood) {
        _todayId = checkIn is Map<String, dynamic> ? checkIn['id'] as int? : null;
        selectedDailyMoodId = _savedMoodId = checkIn is Map<String, dynamic> ? _moodId(checkIn['mood'] as int) : null;
      }
      final insights = await _api.get('/journals/check-ins/insights/') as Map<String, dynamic>;
      final history = <({DateTime day, int mood})>[];
      // 50 a page, newest first: eight pages covers the one-year range.
      for (var page = 1; page <= 8; page++) {
        final body = await _api.get('/journals/check-ins/', query: {'page': '$page', 'page_size': '50'}) as Map<String, dynamic>;
        for (final r in rowsOf(body)) {
          history.add((day: DateTime.parse(r['local_date'] as String), mood: r['mood'] as int));
        }
        if (body['next'] == null) break;
      }
      loaded = true;
      _applyProgress(insights, history.reversed.toList());
      error = null;
    } on ApiException catch (e) {
      error = e.message;
    }
    notifyListeners();
  }

  void _applyProgress(Map<String, dynamic> insights, List<({DateTime day, int mood})> history) {
    final month = (insights['windows'] as Map<String, dynamic>)['30'] as Map<String, dynamic>;
    final now = DateTime.now();
    final series = <String, List<double>>{};
    for (final range in const {'30d': 30, '90d': 90, '1y': 365}.entries) {
      final from = now.subtract(Duration(days: range.value));
      series[range.key] = [for (final h in history) if (h.day.isAfter(from)) (h.mood - 1) / 4];
    }
    final tags = (month['top_tags'] as List? ?? const []).whereType<Map<String, dynamic>>().toList();
    setProgress(
      streak: insights['streak'] as int? ?? 0,
      average: (month['average_mood'] as num?)?.toDouble(),
      series: series,
      labels: const {'30d': ['30 days ago', 'Today'], '90d': ['90 days ago', 'Today'], '1y': ['1 year ago', 'Today']},
      newInsights: [
        if (tags.isNotEmpty)
          ProgressInsight(
            icon: Icons.favorite_border,
            iconBackground: AppColors.dailyOkay,
            title: 'What you felt most',
            description: 'In the last 30 days: ${tags.map((t) => t['tag']).join(', ')}.',
          ),
      ],
    );
  }

  /// Forget everything on sign-out.
  void reset() {
    selectedDailyMoodId = _savedMoodId = null;
    _todayId = null;
    _account++;
    _moodTaps++;
    _moodVersion++;
    error = null;
    loaded = false;
    setProgress(streak: 0);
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
