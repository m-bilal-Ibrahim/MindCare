import 'dart:async';

import 'package:flutter/material.dart';

import '../core/security/secure_storage_service.dart';
import '../core/services/api_client.dart';
import '../core/services/auth_api.dart';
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

  void setSortMode(String mode) {
    sortMode = mode;
    notifyListeners();
  }

  List<Therapist> get filteredTherapists {
    // The search box is answered by the server; only the chips filter here.
    final results = therapists.where((t) => selectedFilter == 'All' || t.specialty.toLowerCase().contains(selectedFilter.toLowerCase())).toList();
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
    final results = await Future.wait([_api.get('/relationships/current/'), _api.get('/relationships/requests/')]);
    final relationship = (results[0] as Map<String, dynamic>)['relationship'] as Map<String, dynamic>?;
    current = relationship == null ? null : Therapist.fromJson(relationship['psychologist'] as Map<String, dynamic>);
    currentSince = DateTime.tryParse(relationship?['responded_at'] as String? ?? '')?.toLocal();
    pendingCare = rowsOf(results[1]).where((r) => r['status'] == 'pending').firstOrNull;
    notifyListeners();
  }

  int _directoryPage = 1;
  bool directoryHasMore = false;
  bool _loadingMore = false;

  Future<Map<String, dynamic>> _directory(int page) async {
    final search = searchQuery.trim();
    return await _api.get('/psychologists/directory/', query: {
      'page': '$page',
      'page_size': '20',
      if (search.isNotEmpty) 'search': search,
    }) as Map<String, dynamic>;
  }

  Future<void> loadDirectory() async {
    await Future.wait([loadCare(), _loadFirstPage(), loadBookmarks()]);
  }

  Future<void> _loadFirstPage() async {
    final query = searchQuery;
    final body = await _directory(1);
    if (query != searchQuery) return; // a newer search is on its way
    therapists = rowsOf(body).map(Therapist.fromJson).toList();
    _directoryPage = 1;
    directoryHasMore = body['next'] != null;
    notifyListeners();
  }

  /// The next page, for infinite scroll. A failure leaves the list as it is.
  Future<void> loadMoreDirectory() async {
    if (!directoryHasMore || _loadingMore) return;
    _loadingMore = true;
    final query = searchQuery;
    try {
      final body = await _directory(_directoryPage + 1);
      if (query != searchQuery) return;
      therapists = [...therapists, ...rowsOf(body).map(Therapist.fromJson)];
      _directoryPage++;
      directoryHasMore = body['next'] != null;
      notifyListeners();
    } on ApiException catch (_) {
    } finally {
      _loadingMore = false;
    }
  }

  Timer? _searchDebounce;

  /// Searches the whole directory on the server once typing pauses.
  void searchDirectory(String query) {
    searchQuery = query;
    notifyListeners();
    _searchDebounce?.cancel();
    _searchDebounce = Timer(const Duration(milliseconds: 400), () async {
      try {
        await _loadFirstPage();
      } on ApiException catch (_) {}
    });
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

  // ----- Messages -----
  /// Chats with every psychologist, past ones too: last message first, then
  /// the ones nobody has written in yet.
  List<Map<String, dynamic>> conversations = const [];

  int get unreadMessages => conversations.fold(0, (sum, c) => sum + (c['unread_count'] as int? ?? 0));

  Map<String, dynamic>? conversationWith(int psychologistId) =>
      conversations.where((c) => (c['other_party'] as Map<String, dynamic>)['id'] == psychologistId).firstOrNull;

  Future<void> loadConversations() async {
    String last(Map<String, dynamic> c) => c['last_message_at'] as String? ?? '';
    conversations = rowsOf(await _api.get('/messaging/conversations/', query: {'page_size': '50'}))..sort((a, b) => last(b).compareTo(last(a)));
    notifyListeners();
  }

  /// For the unread badge: a failure leaves the last known list.
  Future<void> refreshConversations() async {
    try {
      await loadConversations();
    } on ApiException catch (_) {}
  }

  /// Questions to psychologists before any care, newest first.
  List<Map<String, dynamic>> enquiries = const [];

  Map<String, dynamic>? enquiryWith(int psychologistId) =>
      enquiries.where((e) => (e['other_party'] as Map<String, dynamic>)['psychologist_id'] == psychologistId).firstOrNull;

  Future<void> loadEnquiries() async {
    enquiries = rowsOf(await _api.get('/messaging/enquiries/', query: {'page_size': '50'}));
    notifyListeners();
  }

  /// Whether this psychologist takes enquiries. A private profile is a 404.
  Future<bool> hasPublicProfile(int id) async {
    try {
      await _api.get('/psychologists/public/$id/');
      return true;
    } on ApiException catch (_) {
      return false;
    }
  }

  final Map<int, Future<Therapist?>> _profiles = {};

  /// The directory profile behind a chat, fetched once. Null when it isn't
  /// listed or couldn't be loaded (asked again next time).
  Future<Therapist?> profileOf(int id) => _profiles[id] ??= fetchTherapist(id).then<Therapist?>((t) => t).catchError((Object _) {
        _profiles.remove(id);
        return null;
      }, test: (e) => e is ApiException);

  // ----- Saved psychologists -----
  // shortcut: kept on this phone per account, move to the backend once it has an endpoint.
  Set<int> bookmarkedTherapistIds = {};

  bool isBookmarked(int id) => bookmarkedTherapistIds.contains(id);

  Future<String?> _userId() async {
    final token = await SecureStorageService.instance.getAuthToken();
    return token == null ? null : AuthApi.claim(token, 'user_id');
  }

  Future<void> loadBookmarks() async {
    try {
      final user = await _userId();
      bookmarkedTherapistIds = user == null ? {} : await SecureStorageService.instance.getSavedPsychologists(user);
      notifyListeners();
    } catch (_) {
      // Unreadable storage: the bookmarks just show as empty.
    }
  }

  /// Saves or removes a psychologist. False when it couldn't be stored.
  Future<bool> toggleBookmark(int id) async {
    try {
      final user = (await _userId())!;
      final ids = await SecureStorageService.instance.getSavedPsychologists(user);
      if (!ids.remove(id)) ids.add(id);
      await SecureStorageService.instance.setSavedPsychologists(user, ids);
      bookmarkedTherapistIds = ids;
      notifyListeners();
      return true;
    } catch (_) {
      return false;
    }
  }

  /// The saved psychologists as they are today, last saved first. Ones the
  /// directory no longer lists (404) are left out.
  Future<List<Therapist>> fetchSaved() async {
    await loadBookmarks();
    final results = await Future.wait<Therapist?>([
      loadCare().then((_) => null),
      for (final id in bookmarkedTherapistIds.toList().reversed)
        fetchTherapist(id).then<Therapist?>((t) => t).catchError((Object _) => null, test: (e) => e is ApiException && e.statusCode == 404),
    ]);
    return results.nonNulls.toList();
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

  /// The first load is running, so "none booked" isn't known yet.
  bool loadingSessions = false;
  bool _sessionsLoaded = false;

  /// Requested, proposed and confirmed sessions, soonest first.
  List<Map<String, dynamic>> get openSessions => sessions.where((s) => _openStatuses.contains(s['status'])).toList()
    ..sort((a, b) => (a['starts_at'] as String).compareTo(b['starts_at'] as String));

  Map<String, dynamic>? get nextConfirmed => openSessions.where((s) => s['status'] == 'confirmed').firstOrNull;

  String? get nextConfirmedLabel => nextConfirmed == null ? null : sessionTimeLabel(nextConfirmed!['starts_at'] as String);

  Future<void> _loadSessions() async {
    sessions = rowsOf(await _api.get('/appointments/sessions/', query: {'page_size': '50'}));
    _sessionsLoaded = true;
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
    loadingSessions = !_sessionsLoaded;
    if (loadingSessions) notifyListeners();
    try {
      await _loadSessions();
    } on ApiException catch (_) {
    } finally {
      loadingSessions = false;
      notifyListeners();
    }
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
    await Future.wait([loadCare(), _loadSessions()]);
    slotInfo = current == null ? null : await _api.get('/appointments/slots/') as Map<String, dynamic>;
    selectedSlot = null;
    // Opens on a day that can be booked.
    if (availabilityForSelectedDay.isEmpty && firstOpenDay >= 0) selectedDayIndex = firstOpenDay;
    notifyListeners();
  }

  List<ScheduleSlot> availabilityFor(DateTime day) {
    final all = (slotInfo?['slots'] as List? ?? const []).cast<String>();
    return [
      for (final iso in all)
        if (DateUtils.isSameDay(DateTime.parse(iso).toLocal(), day)) ScheduleSlot(DateLabels.time(DateTime.parse(iso).toLocal()), 'free', iso: iso),
    ];
  }

  /// The first day with a free time, or -1.
  int get firstOpenDay => weekDays.indexWhere((d) => availabilityFor(d.day).isNotEmpty);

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

  Future<void> cancelSession(int id, {String note = ''}) async {
    await _api.post('/appointments/sessions/$id/cancel/', {if (note.isNotEmpty) 'note': note});
    await _loadSessions();
    notifyListeners();
  }

  /// Asks for a new time; the session goes back to "requested".
  Future<void> rescheduleSession(int id, String startsAt) async {
    await _api.post('/appointments/sessions/$id/reschedule/', {'starts_at': startsAt});
    await loadSchedule();
  }

  /// Forget everything on sign-out.
  void reset() {
    therapists = const [];
    current = null;
    pendingCare = null;
    selectedTherapist = null;
    _sessionsLoaded = false;
    bookmarkedTherapistIds = {};
    conversations = const [];
    enquiries = const [];
    _profiles.clear();
    sessions = const [];
    upcomingSession = null;
    slotInfo = null;
    selectedSlot = null;
    _searchDebounce?.cancel();
    searchQuery = '';
    directoryHasMore = false;
    notifyListeners();
  }
}
