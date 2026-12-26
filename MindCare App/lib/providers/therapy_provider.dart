import 'package:flutter/material.dart';

import '../core/services/api_client.dart';
import '../core/utils/app_feedback.dart';
import '../core/utils/date_labels.dart';
import '../models/therapy_data.dart';

const _openStatuses = {'requested', 'proposed', 'confirmed'};

/// "Fri 2/1 · 5:00 PM" in the phone's timezone.
String sessionTimeLabel(String iso) {
  final t = DateTime.parse(iso).toLocal();
  return '${DateLabels.weekdayShort(t)} ${t.day}/${t.month} · ${DateLabels.time(t)}';
}

/// The directory, the patient's psychologist, sessions and free slots.
/// The loaders and actions throw [ApiException] for the screen to show.
class TherapyProvider extends ChangeNotifier {
  TherapyProvider([ApiClient? api]) : _api = api ?? ApiClient.instance;

  final ApiClient _api;

  // ----- Browse -----
  List<Therapist> therapists = const [];

  static const List<String> filterChips = ['All', 'Anxiety', 'Depression', 'Couples', 'Trauma'];
  String selectedFilter = 'All';
  String searchQuery = '';

  /// 'default' | 'price_low'. Ratings and trials don't exist in the backend.
  String sortMode = 'default';

  void setFilter(String filter) {
    selectedFilter = filter;
    notifyListeners();
  }

  void setSearchQuery(String query) {
    searchQuery = query;
    notifyListeners();
  }

  void setSortMode(String mode) {
    sortMode = mode;
    notifyListeners();
  }

  List<Therapist> get filteredTherapists {
    final q = searchQuery.trim().toLowerCase();
    final results = therapists.where((t) {
      final matchesFilter = selectedFilter == 'All' || t.specialty.toLowerCase().contains(selectedFilter.toLowerCase());
      return matchesFilter && (q.isEmpty || '${t.name} ${t.specialty} ${t.languages}'.toLowerCase().contains(q));
    }).toList();
    if (sortMode == 'price_low') results.sort((a, b) => (a.fee ?? 1 << 30).compareTo(b.fee ?? 1 << 30));
    return results;
  }

  // ----- Care -----
  /// The psychologist who accepted the patient, or null.
  Therapist? current;

  DateTime? currentSince;

  Future<Therapist> fetchTherapist(int id) async => Therapist.fromJson(await _api.get('/psychologists/directory/$id/') as Map<String, dynamic>);

  /// The care request still waiting for an answer.
  Map<String, dynamic>? pendingCare;

  Future<void> loadCare() async {
    final relationship = (await _api.get('/relationships/current/') as Map<String, dynamic>)['relationship'] as Map<String, dynamic>?;
    current = relationship == null ? null : Therapist.fromJson(relationship['psychologist'] as Map<String, dynamic>);
    currentSince = DateTime.tryParse(relationship?['responded_at'] as String? ?? '')?.toLocal();
    pendingCare = rowsOf(await _api.get('/relationships/requests/')).where((r) => r['status'] == 'pending').firstOrNull;
    notifyListeners();
  }

  Future<void> loadDirectory() async {
    await loadCare();
    final all = <Therapist>[];
    for (var page = 1; page <= 5; page++) {
      final body = await _api.get('/psychologists/directory/', query: {'page': '$page', 'page_size': '50'}) as Map<String, dynamic>;
      all.addAll(rowsOf(body).map(Therapist.fromJson));
      if (body['next'] == null) break;
    }
    therapists = all;
    notifyListeners();
  }

  Future<void> requestCare(int id) async {
    await _api.post('/relationships/requests/', {'psychologist': id});
    await loadCare();
  }

  Future<void> cancelCareRequest() async {
    await _api.post('/relationships/requests/${pendingCare!['id']}/cancel/', const {});
    await loadCare();
  }

  Future<void> endCare() async {
    await _api.post('/relationships/current/end/', {'confirm': true});
    await loadCare();
    await load();
  }

  Future<void> sendMessage(String text) async {
    final conversations = rowsOf(await _api.get('/messaging/conversations/'));
    final open = conversations.where((c) => c['can_send'] != false).firstOrNull;
    if (open == null) throw const ApiException(403, 'You can message a psychologist once they accept your request.');
    await _api.post('/messaging/conversations/${open['id']}/messages/', {'body': text});
  }

  // ----- Bookmarks (this device, this run) -----
  final Set<int> bookmarkedTherapistIds = {};

  bool isBookmarked(int id) => bookmarkedTherapistIds.contains(id);

  void toggleBookmark(int id) {
    if (!bookmarkedTherapistIds.remove(id)) bookmarkedTherapistIds.add(id);
    notifyListeners();
  }

  // ----- Plan -----
  /// The psychologist being looked at.
  Therapist? selectedTherapist;

  void selectTherapist(Therapist therapist) {
    selectedTherapist = therapist;
    notifyListeners();
  }

  // ----- Sessions -----
  List<Map<String, dynamic>> sessions = const [];
  UpcomingSession? upcomingSession;

  /// Requested, proposed and confirmed sessions, soonest first.
  List<Map<String, dynamic>> get openSessions => sessions.where((s) => _openStatuses.contains(s['status'])).toList()
    ..sort((a, b) => (a['starts_at'] as String).compareTo(b['starts_at'] as String));

  Map<String, dynamic>? get nextConfirmed => openSessions.where((s) => s['status'] == 'confirmed').firstOrNull;

  String? get nextConfirmedLabel => nextConfirmed == null ? null : sessionTimeLabel(nextConfirmed!['starts_at'] as String);

  Future<void> _loadSessions() async {
    sessions = rowsOf(await _api.get('/appointments/sessions/', query: {'page_size': '50'}));
    final now = DateTime.now();
    final next = openSessions.where((s) => DateTime.parse(s['starts_at'] as String).isAfter(now)).firstOrNull;
    upcomingSession = next == null
        ? null
        : UpcomingSession(
            startsAt: DateTime.parse(next['starts_at'] as String).toLocal(),
            therapistName: (next['psychologist'] as Map<String, dynamic>)['full_name'] as String,
            mode: 'Online',
          );
  }

  /// For the Home card: failures are left for the sessions screen to show.
  Future<void> load() async {
    try {
      await _loadSessions();
      notifyListeners();
    } on ApiException catch (_) {}
  }

  // ----- Schedule -----
  /// GET /appointments/slots/, or null without an accepted psychologist.
  Map<String, dynamic>? slotInfo;

  /// The next thirty days, starting today (the booking window).
  static List<WeekDay> get weekDays {
    final now = DateTime.now();
    final today = DateTime(now.year, now.month, now.day);
    return List.generate(30, (i) => WeekDay(DateTime(today.year, today.month, today.day + i)));
  }

  int selectedDayIndex = 0;
  ScheduleSlot? selectedSlot;

  Future<void> loadSchedule() async {
    await loadCare();
    await _loadSessions();
    slotInfo = current == null ? null : await _api.get('/appointments/slots/') as Map<String, dynamic>;
    selectedSlot = null;
    notifyListeners();
  }

  List<ScheduleSlot> availabilityFor(DateTime day) {
    final all = (slotInfo?['slots'] as List? ?? const []).cast<String>();
    return [
      for (final iso in all)
        if (DateUtils.isSameDay(DateTime.parse(iso).toLocal(), day)) ScheduleSlot(DateLabels.time(DateTime.parse(iso).toLocal()), 'free', iso: iso),
    ];
  }

  List<ScheduleSlot> get availabilityForSelectedDay => availabilityFor(weekDays[selectedDayIndex].day);

  void selectDay(int index) {
    selectedDayIndex = index;
    selectedSlot = null;
    notifyListeners();
  }

  void selectSlot(ScheduleSlot slot) {
    selectedSlot = slot;
    notifyListeners();
  }

  Future<void> requestSession() async {
    await _api.post('/appointments/sessions/', {'starts_at': selectedSlot!.iso});
    await loadSchedule();
  }

  Future<void> acceptSession(int id) async {
    await _api.post('/appointments/sessions/$id/accept/', const {});
    await loadSchedule();
  }

  Future<void> cancelSession(int id) async {
    await _api.post('/appointments/sessions/$id/cancel/', const {});
    await _loadSessions();
    notifyListeners();
  }

  /// Forget everything on sign-out.
  void reset() {
    therapists = const [];
    current = null;
    pendingCare = null;
    selectedTherapist = null;
    bookmarkedTherapistIds.clear();
    sessions = const [];
    upcomingSession = null;
    slotInfo = null;
    selectedSlot = null;
    notifyListeners();
  }
}
