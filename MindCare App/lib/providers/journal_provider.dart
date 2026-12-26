import 'package:flutter/material.dart';

import '../core/services/api_client.dart';
import '../core/utils/app_feedback.dart';
import '../models/premium_data.dart';

/// The patient's private journal (/journals/entries/). Only they can read it.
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
      // shortcut: the newest 50 entries; add paging when someone has more.
      _entries = rowsOf(await _api.get(_base, query: {'page_size': '50'})).map(JournalEntry.fromJson).toList();
      loaded = true;
    } on ApiException catch (e) {
      error = e.message;
    }
    notifyListeners();
  }

  /// Saves a new entry. Throws [ApiException] with the backend's message.
  Future<void> addEntry({required String body, String? title}) async {
    final saved = await _api.post(_base, {
      'body': body.trim(),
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

  JournalEntry? byId(String id) => _entries.where((e) => e.id == id).firstOrNull;

  /// Forget everything on sign-out.
  void reset() {
    _entries = const [];
    loaded = false;
    error = null;
    notifyListeners();
  }
}
