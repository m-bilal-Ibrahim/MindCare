import 'package:flutter/material.dart';

import '../core/services/api_client.dart';
import '../core/services/care_plan_api.dart';
import '../models/care_plan_data.dart';
import 'motivation_provider.dart' show Loadable;

/// The patient's care plans: the list (one per psychologist) and the open plan.
class CarePlanProvider extends ChangeNotifier {
  CarePlanProvider([CarePlanApi? api]) : _api = api ?? CarePlanApi();

  final CarePlanApi _api;

  Loadable<List<CarePlanSummary>> plans = const Loadable();
  Loadable<CarePlan> plan = const Loadable();
  int? selectedId;
  int _request = 0;

  /// Loads the list, then opens [planId] or the most relevant plan
  /// (a trackable one first, then the most recently updated).
  Future<void> load({int? planId}) async {
    final request = ++_request;
    plans = Loadable(data: plans.data, loading: true);
    if (planId != null || !plan.hasData) plan = const Loadable(loading: true);
    notifyListeners();
    try {
      final rows = await _api.plans();
      if (request != _request) return;
      plans = Loadable(data: rows);
      if (rows.isEmpty) {
        selectedId = null;
        plan = const Loadable();
        notifyListeners();
        return;
      }
      final wanted = planId ?? selectedId;
      final pick = rows.any((r) => r.id == wanted) ? wanted! : _preferred(rows).id;
      await _loadPlan(pick, request);
    } on ApiException catch (e) {
      if (request != _request) return;
      plans = Loadable(data: plans.data, error: e.message, sessionExpired: e.isSessionExpired);
      plan = const Loadable();
      notifyListeners();
    }
  }

  void ensureLoaded() {
    if (!plans.hasData && !plans.loading) load();
  }

  Future<void> open(int planId) => _loadPlan(planId, ++_request);

  Future<void> reloadPlan() async {
    if (selectedId != null) await _loadPlan(selectedId!, ++_request, keep: true);
  }

  Future<void> _loadPlan(int id, int request, {bool keep = false}) async {
    selectedId = id;
    plan = Loadable(data: keep ? plan.data : null, loading: true);
    notifyListeners();
    try {
      final p = await _api.plan(id);
      if (request != _request) return;
      plan = Loadable(data: p);
    } on ApiException catch (e) {
      if (request != _request) return;
      plan = Loadable(error: e.statusCode == 404 ? 'This care plan is no longer available.' : e.message, sessionExpired: e.isSessionExpired);
    }
    notifyListeners();
  }

  static CarePlanSummary _preferred(List<CarePlanSummary> rows) {
    final sorted = [...rows]..sort((a, b) {
        if (a.canTrack != b.canTrack) return a.canTrack ? -1 : 1;
        final at = a.updatedAt, bt = b.updatedAt;
        if (at == null || bt == null) return 0;
        return bt.compareTo(at);
      });
    return sorted.first;
  }

  /// Marks [task] done. Returns the error message, or null on success.
  Future<String?> markDone(CareTask task, {bool yesterday = false, String? note, int? difficulty}) async {
    return _track(task, true, (p) => _api.complete(p.id, task.id, localDate: yesterday ? p.yesterdayKey : null, note: note, difficulty: difficulty));
  }

  /// Takes back today's tick. Returns the error message, or null on success.
  Future<String?> undoToday(CareTask task) => _track(task, false, (p) => _api.undo(p.id, task.id, p.todayKey));

  /// Ticks still on their way to the server, by task id, so the tile changes
  /// at once.
  final Map<int, bool> pendingTicks = {};

  Future<String?> _track(CareTask task, bool ticked, Future<void> Function(CarePlan plan) call) async {
    final p = plan.data;
    if (p == null) return 'This care plan is still loading.';
    pendingTicks[task.id] = ticked;
    notifyListeners();
    try {
      await call(p);
      await reloadPlan();
      return null;
    } on ApiException catch (e) {
      if (e.statusCode == 403) await reloadPlan(); // care ended or paused: show it read-only
      return e.message;
    } finally {
      pendingTicks.remove(task.id);
      notifyListeners();
    }
  }

  /// Forget everything on sign-out.
  void reset() {
    plans = const Loadable();
    plan = const Loadable();
    selectedId = null;
    _request++;
    notifyListeners();
  }
}
