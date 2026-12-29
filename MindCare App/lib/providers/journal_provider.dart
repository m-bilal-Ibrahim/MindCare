import 'package:flutter/material.dart';

import '../core/services/api_client.dart';
import '../core/utils/app_feedback.dart';
import '../models/premium_data.dart';

/// The patient's journal (/journals/entries/). Private, except the entries
/// they share with their current psychologist.
class JournalProvider extends ChangeNotifier {
  JournalProvider([ApiClient? api]) : _api = api ?? ApiClient.instance;

  static const _base = '/journals/entries/';

  final ApiClient _api;
  List<JournalEntry> _entries = const [];

  /// Newest first.
  List<JournalEntry> get entries => _entries;

  bool loaded = false;
  String? error;

  Future<void> load() async {
    error = null;
    notifyListeners();
    try {
      final body = await _api.get(_base, query: {'page_size': '50'}) as Map<String, dynamic>;
      _entries = rowsOf(body).map(JournalEntry.fromJson).toList();
      _page = 1;
      hasMore = body['next'] != null;
      loaded = true;
    } on ApiException catch (e) {
      error = e.message;
    }
    notifyListeners();
  }

  int _page = 1;
  bool hasMore = false;
  bool _loadingMore = false;

  Future<void> loadMore() async {
    if (!hasMore || _loadingMore) return;
    _loadingMore = true;
    try {
      final body = await _api.get(_base, query: {'page': '${_page + 1}', 'page_size': '50'}) as Map<String, dynamic>;
      final seen = {for (final e in _entries) e.id};
      _entries = [..._entries, ...rowsOf(body).map(JournalEntry.fromJson).where((e) => !seen.contains(e.id))];
      _page++;
      hasMore = body['next'] != null;
      notifyListeners();
    } on ApiException catch (_) {
      // Scrolling again retries.
    } finally {
      _loadingMore = false;
    }
  }

  /// Saves a new entry. Throws [ApiException] with the backend's message.
  Future<void> addEntry({required String body, String? title, int? mood}) async {
    final saved = await _api.post(_base, {
      'body': body.trim(),
      if (mood != null) 'mood': mood,
      if (title != null && title.trim().isNotEmpty) 'title': title.trim(),
    }) as Map<String, dynamic>;
    _entries = [JournalEntry.fromJson(saved), ..._entries];
    notifyListeners();
  }

  Future<void> deleteEntry(String id) async {
    await _api.delete('$_base$id/');
    _entries = [for (final e in _entries) if (e.id != id) e];
    notifyListeners();
  }

  /// Shares one entry with the current psychologist, or takes it back.
  Future<void> setShared(String id, bool shared) async {
    final path = '$_base$id/share/';
    final saved = JournalEntry.fromJson(await (shared ? _api.post(path, const {}) : _api.delete(path)) as Map<String, dynamic>);
    _entries = [for (final e in _entries) e.id == id ? saved : e];
    notifyListeners();
  }

  JournalEntry? byId(String id) => _entries.where((e) => e.id == id).firstOrNull;

  /// Forget everything on sign-out.
  void reset() {
    _entries = const [];
    loaded = false;
    hasMore = false;
    error = null;
    notifyListeners();
  }
}
