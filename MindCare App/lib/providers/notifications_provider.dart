import 'package:flutter/material.dart';
import '../core/services/api_client.dart';
import '../models/notification_data.dart';

/// In-app notifications from /notifications/.
class NotificationsProvider extends ChangeNotifier {
  NotificationsProvider([ApiClient? api]) : _api = api ?? ApiClient.instance;

  final ApiClient _api;

  List<NotificationItem> _items = [];
  bool loading = false;
  bool loaded = false;
  String? error;
  bool sessionExpired = false;

  void setItems(List<NotificationItem> items) {
    _items = items;
    notifyListeners();
  }

  Future<void> load() async {
    loading = true;
    notifyListeners();
    try {
      final body = await _api.get('/notifications/', query: {'page_size': '50'}) as Map<String, dynamic>;
      _items = _parse(body);
      _page = 1;
      hasMore = body['next'] != null;
      error = null;
      loaded = true;
    } on ApiException catch (e) {
      error = e.message;
      sessionExpired = e.isSessionExpired;
    } finally {
      loading = false;
      notifyListeners();
    }
  }

  int _page = 1;
  bool hasMore = false;
  bool _loadingMore = false;

  static List<NotificationItem> _parse(Map<String, dynamic> body) =>
      (body['results'] as List? ?? const []).whereType<Map<String, dynamic>>().map(NotificationItem.fromJson).toList();

  Future<void> loadMore() async {
    if (!hasMore || _loadingMore || loading) return;
    _loadingMore = true;
    try {
      final body = await _api.get('/notifications/', query: {'page': '${_page + 1}', 'page_size': '50'}) as Map<String, dynamic>;
      final seen = {for (final n in _items) n.id};
      _items = [..._items, ..._parse(body).where((n) => !seen.contains(n.id))];
      _page++;
      hasMore = body['next'] != null;
      notifyListeners();
    } on ApiException catch (_) {
      // Scrolling again retries.
    } finally {
      _loadingMore = false;
    }
  }

  List<NotificationItem> get todayItems => _items.where((n) => n.isToday).toList();
  List<NotificationItem> get earlierItems => _items.where((n) => !n.isToday).toList();
  int get unreadCount => _items.where((n) => !n.isRead).length;

  Future<void> markAllRead() async {
    final before = _items;
    _items = _items.map((n) => n.copyWith(isRead: true)).toList();
    notifyListeners();
    try {
      await _api.post('/notifications/read-all/', const {});
    } on ApiException catch (_) {
      _items = before;
      notifyListeners();
    }
  }

  Future<void> markRead(String id) async {
    final index = _items.indexWhere((n) => n.id == id);
    if (index == -1 || _items[index].isRead) return;
    final updated = List<NotificationItem>.from(_items);
    updated[index] = updated[index].copyWith(isRead: true);
    _items = updated;
    notifyListeners();
    try {
      await _api.post('/notifications/$id/read/', const {});
    } on ApiException catch (_) {
      // Stays read here; the next load shows the backend's state.
    }
  }

  /// Forget everything on sign-out.
  void reset() {
    _items = [];
    loaded = false;
    hasMore = false;
    error = null;
    notifyListeners();
  }
}
