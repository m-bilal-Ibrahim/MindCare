import 'package:flutter/material.dart';

import '../core/services/api_client.dart';
import '../core/utils/app_feedback.dart';
import '../core/utils/date_labels.dart';
import '../models/account_data.dart';

/// Rewards, past sessions and emergency contacts, all from the backend.
class AccountProvider extends ChangeNotifier {
  AccountProvider([ApiClient? api]) : _api = api ?? ApiClient.instance;

  final ApiClient _api;

  // ----- Rewards -----
  bool rewardsEnabled = true;
  int levelNumber = 1;
  int currentPoints = 0;
  int? nextLevelPoints;
  int checkinStreak = 0;
  int longestStreak = 0;
  int statsSessions = 0;
  int statsJournals = 0;
  int? statsExercises;
  List<RewardBadge> badges = const [];
  List<EarnTask> earnTasks = const [];
  List<Map<String, dynamic>> vouchers = const [];
  bool paymentsAvailable = false;

  int get badgesUnlocked => badges.where((b) => b.unlocked).length;
  int get badgesTotal => badges.length;

  static RewardBadge _badge(Map<String, dynamic> b) {
    final earned = DateTime.tryParse(b['earned_at'] as String? ?? '')?.toLocal();
    return RewardBadge(
      icon: Icons.emoji_events_outlined,
      iconColor: const Color(0xFFEF7425),
      name: '${b['title']}',
      unlocked: earned != null,
      description: '${b['description']}',
      criteria: '${b['description']}',
      unlockedDate: earned == null ? null : '${earned.day}/${earned.month}/${earned.year}',
    );
  }

  Future<void> loadRewards() async {
    final me = await _api.get('/rewards/me/') as Map<String, dynamic>;
    rewardsEnabled = me['enabled'] == true;
    if (!rewardsEnabled) return notifyListeners();
    levelNumber = me['level'] as int? ?? 1;
    currentPoints = me['xp'] as int? ?? 0;
    nextLevelPoints = me['next_level_xp'] as int?;
    checkinStreak = me['current_streak'] as int? ?? 0;
    longestStreak = me['longest_streak'] as int? ?? 0;
    statsExercises = me['exercises_completed'] as int?;
    final results = await Future.wait([
      _api.get('/rewards/me/badges/'),
      _api.get('/rewards/me/vouchers/'),
      _api.get('/appointments/sessions/', query: {'page_size': '50'}),
      _api.get('/journals/entries/', query: {'page_size': '50'}),
      _api.get('/journals/check-ins/today/'),
    ]);
    badges = rowsOf(results[0]).map(_badge).toList();
    final v = results[1] as Map<String, dynamic>;
    vouchers = rowsOf(v['vouchers']);
    paymentsAvailable = v['payments_available'] == true;

    final now = DateTime.now();
    bool recent(String? iso) => now.difference(DateTime.parse(iso!)).inDays < 30;
    statsSessions = rowsOf(results[2]).where((s) => s['status'] == 'completed' && recent(s['starts_at'] as String)).length;
    final entries = rowsOf(results[3]);
    statsJournals = entries.where((e) => recent(e['created_at'] as String)).length;
    final checkedIn = results[4] as Map<String, dynamic>;
    earnTasks = [
      EarnTask(title: 'Daily check-in', subtitle: 'Pick a mood, anything.', points: 10, done: checkedIn['check_in'] != null),
      const EarnTask(title: 'Complete an exercise', subtitle: 'Any wellness practice or routine.', points: 5, done: false),
      EarnTask(
        title: 'Journal an entry',
        subtitle: 'A few lines is enough.',
        points: 5,
        done: entries.any((e) => DateUtils.isSameDay(DateTime.parse(e['created_at'] as String).toLocal(), now)),
      ),
    ];
    notifyListeners();
  }

  Future<void> setRewardsEnabled(bool on) async {
    await _api.patch('/rewards/me/settings/', {'enabled': on});
    await loadRewards();
  }

  // ----- Circle contacts (people SOS can notify) -----
  List<CircleContact> circleContacts = const [];

  Future<void> loadContacts() async {
    circleContacts = [
      for (final c in rowsOf(await _api.get('/emergency/contacts/')))
        CircleContact(name: '${c['name']}', relation: '${c['relationship']}', avatarColor: const Color(0xFFB85E4E)),
    ];
    notifyListeners();
  }

  // ----- Past sessions and programs -----
  List<PastSession> pastSessions = const [];

  int get pastSessionsCount => pastSessions.length;

  List<PastProgram> pastPrograms = const [];

  /// Care plans that can no longer be tracked (an earlier psychologist's).
  Future<void> loadPastPrograms() async {
    pastPrograms = [
      for (final p in rowsOf(await _api.get('/recommendations/care-plans/')))
        if (p['can_track'] == false)
          PastProgram(
            title: 'Care plan',
            period: 'Last updated ${DateLabels.long(DateTime.parse(p['updated_at'] as String).toLocal())}',
            setBy: (p['psychologist'] as Map<String, dynamic>)['name'] as String,
          ),
    ];
    notifyListeners();
  }

  static const _outcomes = {'completed': 'Completed.', 'no_show': 'Missed.', 'cancelled': 'Cancelled.', 'expired': 'Expired before it was confirmed.'};

  /// What the psychologist wrote for the patient to read; null until they do.
  ({String text, String by, DateTime at})? therapistSummary;

  Future<void> loadPastSessions() async {
    final progress = await _api.get('/clinical-notes/me/progress/') as Map<String, dynamic>;
    final summary = progress['summary'] as Map<String, dynamic>?;
    therapistSummary = summary == null
        ? null
        : (
            text: summary['text'] as String,
            by: (summary['psychologist'] as Map<String, dynamic>)['full_name'] as String,
            at: DateTime.parse(summary['updated_at'] as String).toLocal(),
          );
    pastSessions = [
      for (final s in rowsOf(await _api.get('/appointments/sessions/', query: {'page_size': '50'})))
        if (_outcomes.containsKey(s['status']))
          PastSession(
            therapistName: (s['psychologist'] as Map<String, dynamic>)['full_name'] as String,
            date: DateLabels.long(DateTime.parse(s['starts_at'] as String).toLocal()),
            durationMinutes: s['duration_minutes'] as int? ?? 0,
            summary: _outcomes[s['status']]!,
          ),
    ];
    notifyListeners();
  }

  /// Forget everything on sign-out.
  void reset() {
    levelNumber = 1;
    currentPoints = 0;
    nextLevelPoints = null;
    checkinStreak = longestStreak = statsSessions = statsJournals = 0;
    badges = const [];
    therapistSummary = null;
    earnTasks = const [];
    vouchers = const [];
    circleContacts = const [];
    pastSessions = const [];
    pastPrograms = const [];
    statsExercises = null;
    notifyListeners();
  }
}
