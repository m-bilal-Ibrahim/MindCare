import 'package:flutter/material.dart';

import '../core/services/api_client.dart';
import '../core/services/wellness_api.dart';
import '../models/wellness_data.dart';
import 'motivation_provider.dart' show Loadable;

/// Wellness library list, saved items and favourite toggles.
class WellnessProvider extends ChangeNotifier {
  WellnessProvider([WellnessApi? api]) : _api = api ?? WellnessApi();

  final WellnessApi _api;

  // ----- Library -----
  WellnessFilters filters = const WellnessFilters();
  Loadable<List<WellnessItem>> library = const Loadable();
  bool libraryHasMore = false;
  bool loadingMore = false;
  String? disclaimer;

  /// Nothing has been published at all, whatever the filters.
  bool libraryEmpty = false;
  int _libraryPage = 1;
  int _libraryRequest = 0;

  Future<void> loadLibrary([WellnessFilters? next]) async {
    if (next != null) filters = next;
    final request = ++_libraryRequest;
    library = Loadable(data: null, loading: true);
    notifyListeners();
    try {
      final page = await _api.items(filters);
      final empty = page.items.isEmpty && (filters.isEmpty || (await _api.items(const WellnessFilters())).items.isEmpty);
      if (request != _libraryRequest) return; // a newer filter won
      libraryEmpty = empty;
      _libraryPage = 1;
      library = Loadable(data: page.items);
      libraryHasMore = page.hasMore;
      disclaimer = page.disclaimer ?? disclaimer;
    } on ApiException catch (e) {
      if (request != _libraryRequest) return;
      library = Loadable(error: e.message, sessionExpired: e.isSessionExpired);
    }
    notifyListeners();
  }

  void ensureLibrary() {
    if (!library.hasData && !library.loading) loadLibrary();
  }

  Future<void> loadMoreLibrary() async {
    if (!libraryHasMore || loadingMore || !library.hasData) return;
    loadingMore = true;
    notifyListeners();
    final request = _libraryRequest;
    try {
      final page = await _api.items(filters, page: _libraryPage + 1);
      if (request == _libraryRequest) {
        _libraryPage++;
        library = Loadable(data: [...library.data!, ...page.items]);
        libraryHasMore = page.hasMore;
      }
    } on ApiException catch (_) {
      // Keep what's shown; scrolling again retries.
    } finally {
      loadingMore = false;
      notifyListeners();
    }
  }

  // ----- Saved -----
  Loadable<List<WellnessItem>> saved = const Loadable();

  Future<void> loadSaved() async {
    saved = Loadable(data: saved.data, loading: true);
    notifyListeners();
    try {
      saved = Loadable(data: (await _api.favourites()).items);
    } on ApiException catch (e) {
      saved = Loadable(data: saved.data, error: e.message, sessionExpired: e.isSessionExpired);
    }
    notifyListeners();
  }

  // ----- Favourites -----
  final Map<int, bool> _favouriteOverrides = {};

  bool isFavourite(WellnessItem item) => _favouriteOverrides[item.id] ?? item.isFavourite;

  /// Flips the heart at once and rolls back if the backend refuses.
  /// Returns the error message, or null on success.
  Future<String?> toggleFavourite(WellnessItem item) async {
    final next = !isFavourite(item);
    _favouriteOverrides[item.id] = next;
    notifyListeners();
    try {
      await _api.setFavourite(item.id, next);
      if (!next && saved.data != null) {
        saved = Loadable(data: saved.data!.where((i) => i.id != item.id).toList());
      }
      return null;
    } on ApiException catch (e) {
      _favouriteOverrides[item.id] = !next;
      return e.message;
    } finally {
      notifyListeners();
    }
  }

  Future<WellnessDetail> item(int id) => _api.item(id);

  /// Forget everything on sign-out.
  void reset() {
    filters = const WellnessFilters();
    library = const Loadable();
    saved = const Loadable();
    libraryHasMore = false;
    disclaimer = null;
    _favouriteOverrides.clear();
    _libraryRequest++;
    notifyListeners();
  }
}
