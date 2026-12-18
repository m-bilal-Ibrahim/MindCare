// Care plan shapes from docs/handoff/care-plan-journal.md (patient side).

DateTime? _date(Object? v) => v is String && v.isNotEmpty ? DateTime.tryParse(v) : null;

String _ymd(DateTime d) => '${d.year.toString().padLeft(4, '0')}-${d.month.toString().padLeft(2, '0')}-${d.day.toString().padLeft(2, '0')}';

/// Adherence % for the last 7 / 30 / 90 days; null when nothing recurring was scheduled.
class Adherence {
  const Adherence({this.week, this.month, this.quarter});

  final int? week;
  final int? month;
  final int? quarter;

  factory Adherence.fromJson(Object? json) {
    final m = json is Map<String, dynamic> ? json : const <String, dynamic>{};
    int? n(String k) => (m[k] as num?)?.round();
    return Adherence(week: n('7'), month: n('30'), quarter: n('90'));
  }
}

class CarePlanPerson {
  const CarePlanPerson({required this.id, required this.name});
  final int id;
  final String name;

  factory CarePlanPerson.fromJson(Object? json) {
    final m = json is Map<String, dynamic> ? json : const <String, dynamic>{};
    return CarePlanPerson(id: (m['id'] as num?)?.toInt() ?? 0, name: m['name'] as String? ?? 'Your psychologist');
  }

  String get initials {
    final parts = name.replaceFirst(RegExp(r'^Dr\.?\s+', caseSensitive: false), '').split(RegExp(r'\s+')).where((p) => p.isNotEmpty).toList();
    return parts.take(2).map((p) => p[0].toUpperCase()).join();
  }
}

/// One row of GET /recommendations/care-plans/.
class CarePlanSummary {
  const CarePlanSummary({required this.id, required this.psychologist, required this.canTrack, required this.activeGoals, this.updatedAt});

  final int id;
  final CarePlanPerson psychologist;
  final bool canTrack;
  final int activeGoals;
  final DateTime? updatedAt;

  factory CarePlanSummary.fromJson(Map<String, dynamic> json) => CarePlanSummary(
        id: (json['id'] as num).toInt(),
        psychologist: CarePlanPerson.fromJson(json['psychologist']),
        canTrack: json['can_track'] == true,
        activeGoals: (json['active_goals'] as num?)?.toInt() ?? 0,
        updatedAt: _date(json['updated_at']),
      );
}

/// A wellness library item linked to a task. When the item was hidden,
/// [isAvailable] is false and only [message] is set.
class TaskContent {
  const TaskContent({required this.id, required this.isAvailable, this.kind, this.category, this.title, this.durationMinutes, this.message});

  final int id;
  final bool isAvailable;
  final String? kind;
  final String? category;
  final String? title;
  final int? durationMinutes;
  final String? message;

  static TaskContent? fromJson(Object? json) {
    if (json is! Map<String, dynamic>) return null;
    return TaskContent(
      id: (json['id'] as num).toInt(),
      isAvailable: json['is_available'] == true,
      kind: json['kind'] as String?,
      category: json['category'] as String?,
      title: json['title'] as String?,
      durationMinutes: (json['duration_minutes'] as num?)?.toInt(),
      message: json['message'] as String?,
    );
  }
}

class CareTask {
  const CareTask({
    required this.id,
    required this.goalId,
    required this.title,
    required this.instructions,
    required this.frequency,
    this.timesPerWeek,
    this.startDate,
    this.endDate,
    required this.status,
    required this.doneToday,
    this.lastCompletedOn,
    this.isDone,
    required this.adherence,
    this.content,
  });

  final int id;
  final int goalId;
  final String title;
  final String instructions;

  /// `daily`, `weekly` or `once`.
  final String frequency;
  final int? timesPerWeek;
  final DateTime? startDate;
  final DateTime? endDate;
  final String status;
  final bool doneToday;
  final DateTime? lastCompletedOn;

  /// One-off tasks only: done or not; null for recurring tasks.
  final bool? isDone;
  final Adherence adherence;
  final TaskContent? content;

  bool get isActive => status == 'active';
  bool get isOneOff => isDone != null;
  bool get isChecked => doneToday || isDone == true;

  /// Whether [today] falls within the task's dates.
  bool runsOn(DateTime today) => (startDate == null || !startDate!.isAfter(today)) && (endDate == null || !endDate!.isBefore(today));

  String get scheduleLabel => switch (frequency) {
        'daily' => 'Every day',
        'weekly' => timesPerWeek == null ? 'Weekly' : '$timesPerWeek× a week',
        _ => 'Once',
      };

  factory CareTask.fromJson(Map<String, dynamic> json, int goalId) => CareTask(
        id: (json['id'] as num).toInt(),
        goalId: goalId,
        title: json['title'] as String? ?? '',
        instructions: json['instructions'] as String? ?? '',
        frequency: json['frequency'] as String? ?? '',
        timesPerWeek: (json['times_per_week'] as num?)?.toInt(),
        startDate: _date(json['start_date']),
        endDate: _date(json['end_date']),
        status: json['status'] as String? ?? 'active',
        doneToday: json['done_today'] == true,
        lastCompletedOn: _date(json['last_completed_on']),
        isDone: json['is_done'] as bool?,
        adherence: Adherence.fromJson(json['adherence']),
        content: TaskContent.fromJson(json['content']),
      );
}

class CareGoal {
  const CareGoal({
    required this.id,
    required this.title,
    required this.description,
    required this.category,
    this.targetDate,
    required this.status,
    required this.adherence,
    required this.tasks,
  });

  final int id;
  final String title;
  final String description;
  final String category;
  final DateTime? targetDate;

  /// `active`, `achieved` or `dropped`.
  final String status;
  final Adherence adherence;
  final List<CareTask> tasks;

  bool get isActive => status == 'active';
  List<CareTask> get activeTasks => tasks.where((t) => t.isActive).toList();

  factory CareGoal.fromJson(Map<String, dynamic> json) {
    final id = (json['id'] as num).toInt();
    return CareGoal(
      id: id,
      title: json['title'] as String? ?? '',
      description: json['description'] as String? ?? '',
      category: json['category'] as String? ?? '',
      targetDate: _date(json['target_date']),
      status: json['status'] as String? ?? 'active',
      adherence: Adherence.fromJson(json['adherence']),
      tasks: (json['tasks'] as List? ?? const []).whereType<Map<String, dynamic>>().map((t) => CareTask.fromJson(t, id)).toList(),
    );
  }
}

/// GET /recommendations/care-plans/{id}/.
class CarePlan {
  const CarePlan({required this.id, required this.canTrack, required this.today, required this.psychologist, required this.adherence, required this.goals, this.updatedAt});

  final int id;
  final bool canTrack;

  /// The patient's local day according to the backend.
  final DateTime today;
  final CarePlanPerson psychologist;
  final Adherence adherence;
  final List<CareGoal> goals;
  final DateTime? updatedAt;

  String get todayKey => _ymd(today);
  String get yesterdayKey => _ymd(today.subtract(const Duration(days: 1)));

  List<CareGoal> get activeGoals => goals.where((g) => g.isActive).toList();
  List<CareGoal> get closedGoals => goals.where((g) => !g.isActive).toList();

  /// Active tasks of active goals that run today.
  List<CareTask> get todaysTasks => [
        for (final g in activeGoals)
          for (final t in g.activeTasks)
            if (t.runsOn(today)) t,
      ];

  factory CarePlan.fromJson(Map<String, dynamic> json) {
    final now = DateTime.now();
    return CarePlan(
      id: (json['id'] as num).toInt(),
      canTrack: json['can_track'] == true,
      today: _date(json['today']) ?? DateTime(now.year, now.month, now.day),
      psychologist: CarePlanPerson.fromJson(json['psychologist']),
      adherence: Adherence.fromJson(json['adherence']),
      goals: (json['goals'] as List? ?? const []).whereType<Map<String, dynamic>>().map(CareGoal.fromJson).toList(),
      updatedAt: _date(json['updated_at']),
    );
  }
}
