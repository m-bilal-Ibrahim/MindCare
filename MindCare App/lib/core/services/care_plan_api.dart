import '../../models/care_plan_data.dart';
import 'api_client.dart';

/// Patient care plan endpoints (/recommendations/care-plans/).
class CarePlanApi {
  CarePlanApi([ApiClient? client]) : _api = client ?? ApiClient.instance;

  final ApiClient _api;

  Future<List<CarePlanSummary>> plans() async {
    final body = await _api.get('/recommendations/care-plans/');
    final rows = body is List ? body : (body is Map<String, dynamic> ? body['results'] as List? ?? const [] : const []);
    return rows.whereType<Map<String, dynamic>>().map(CarePlanSummary.fromJson).toList();
  }

  Future<CarePlan> plan(int id) async => CarePlan.fromJson(await _api.get('/recommendations/care-plans/$id/') as Map<String, dynamic>);

  /// Marks a task done. [localDate] is today or yesterday (YYYY-MM-DD); omit for today.
  Future<void> complete(int planId, int taskId, {String? localDate, String? note, int? difficulty}) async {
    await _api.post('/recommendations/care-plans/$planId/tasks/$taskId/completions/', {
      if (localDate != null) 'local_date': localDate,
      if (note != null && note.trim().isNotEmpty) 'note': note.trim(),
      if (difficulty != null) 'difficulty': difficulty,
    });
  }

  /// Removes [taskId]'s completion for [day] (YYYY-MM-DD). The backend allows
  /// this only on the day it was marked.
  Future<void> undo(int planId, int taskId, String day) async {
    final rows = await _api.get('/recommendations/care-plans/$planId/completions/', query: {'days': '7'}) as List;
    for (final r in rows.whereType<Map<String, dynamic>>()) {
      if (r['task'] == taskId && r['local_date'] == day) {
        await _api.delete('/recommendations/care-plans/$planId/tasks/$taskId/completions/${r['id']}/');
        return;
      }
    }
  }
}
