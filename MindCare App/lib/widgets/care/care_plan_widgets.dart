import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/validators.dart';
import '../../main.dart';
import '../../models/care_plan_data.dart';
import '../../models/wellness_data.dart';
import '../../providers/care_plan_provider.dart';
import '../../screens/wellness/wellness_detail_screen.dart';
import '../common/page_skeletons.dart';
import '../common/skeleton.dart';
import '../wellness/wellness_widgets.dart';

const _goalCategories = {
  'exercise': 'Exercise',
  'sleep': 'Sleep',
  'diet': 'Nutrition',
  'mindfulness': 'Mindfulness',
  'social': 'Social',
  'therapy_homework': 'Therapy homework',
  'other': 'Other',
};

IconData goalCategoryIcon(String api) => switch (api) {
      'exercise' => Icons.directions_run,
      'sleep' => Icons.bedtime_outlined,
      'diet' => Icons.restaurant_outlined,
      'mindfulness' => Icons.self_improvement,
      'social' => Icons.groups_outlined,
      'therapy_homework' => Icons.edit_note,
      _ => Icons.flag_outlined,
    };

/// The icon and name over one kind of task or goal.
class CareCategoryHeader extends StatelessWidget {
  const CareCategoryHeader({super.key, required this.category});
  final String category;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(top: 4, bottom: 10),
        child: Row(
          children: [
            Container(
              width: 30,
              height: 30,
              decoration: BoxDecoration(color: AppColors.accent.withValues(alpha: 0.35), borderRadius: BorderRadius.circular(10)),
              child: Icon(goalCategoryIcon(category), size: 17, color: AppColors.accentDeep),
            ),
            const SizedBox(width: 10),
            Text(goalCategoryLabel(category.isEmpty ? 'other' : category), style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14, color: AppColors.textDark)),
          ],
        ),
      );
}

String goalCategoryLabel(String api) =>
    _goalCategories[api] ?? (api.isEmpty ? '' : '${api[0].toUpperCase()}${api.substring(1).replaceAll('_', ' ')}');

String _shortDate(DateTime d) {
  const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  return '${d.day} ${months[d.month - 1]} ${d.year}';
}

/// The linked wellness item: a tappable chip when available, else the backend's message.
class TaskContentLink extends StatelessWidget {
  const TaskContentLink({super.key, required this.content});
  final TaskContent content;

  @override
  Widget build(BuildContext context) {
    if (!content.isAvailable) {
      return Row(
        children: [
          const Icon(Icons.info_outline, size: 14, color: AppColors.textMuted),
          const SizedBox(width: 6),
          Expanded(child: Text(content.message ?? 'This resource is no longer available.', style: AppTextStyles.body(size: 12))),
        ],
      );
    }
    final kind = WellnessKind.fromApi(content.kind);
    final color = wellnessColor(WellnessCategory.fromApi(content.category));
    final meta = [kind?.label, if ((content.durationMinutes ?? 0) > 0) '${content.durationMinutes} min'].whereType<String>().join(' · ');
    return Material(
      color: color.withValues(alpha: 0.1),
      borderRadius: BorderRadius.circular(14),
      child: InkWell(
        borderRadius: BorderRadius.circular(14),
        onTap: () => Navigator.of(context).push(
          MaterialPageRoute(builder: (_) => MobileFrame(child: WellnessDetailScreen(id: content.id))),
        ),
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
          child: Row(
            children: [
              Icon(wellnessIcon(kind), size: 18, color: color),
              const SizedBox(width: 10),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(content.title ?? 'Open in the library', style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13, color: AppColors.textDark)),
                    if (meta.isNotEmpty) Text(meta, style: AppTextStyles.body(size: 11)),
                  ],
                ),
              ),
              const Icon(Icons.chevron_right, size: 18, color: AppColors.textMuted),
            ],
          ),
        ),
      ),
    );
  }
}

/// A task in "Today" with its done checkbox; today's tick can be undone.
class CareTaskTile extends StatelessWidget {
  const CareTaskTile({super.key, required this.task, required this.canTrack, required this.onMarkDone, required this.onUndo});
  final CareTask task;
  final bool canTrack;
  final VoidCallback onMarkDone;
  final VoidCallback onUndo;

  @override
  Widget build(BuildContext context) {
    final pending = context.select<CarePlanProvider, bool?>((p) => p.pendingTicks[task.id]);
    final checked = pending ?? task.isChecked;
    final onTap = !canTrack || pending != null
        ? null
        : !checked
            ? onMarkDone
            : (task.doneToday ? onUndo : null);
    return Container(
      margin: const EdgeInsets.only(bottom: 10),
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(18)),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Semantics(
                checked: checked,
                button: onTap != null,
                label: checked ? (onTap != null ? '${task.title}, done. Undo' : '${task.title}, done') : 'Mark ${task.title} done',
                child: InkWell(
                  key: ValueKey('done-${task.id}'),
                  customBorder: const CircleBorder(),
                  onTap: onTap,
                  child: Container(
                    width: 28,
                    height: 28,
                    decoration: BoxDecoration(
                      shape: BoxShape.circle,
                      color: checked ? AppColors.progressActive : Colors.transparent,
                      border: Border.all(color: checked ? AppColors.progressActive : (canTrack ? AppColors.textMuted : AppColors.border), width: 2),
                    ),
                    child: checked ? const Icon(Icons.check, size: 16, color: Colors.white) : null,
                  ),
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(task.title, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14, color: AppColors.textDark)),
                    const SizedBox(height: 2),
                    Text(
                      [task.scheduleLabel, if (checked) 'done today' else if (task.lastCompletedOn != null) 'last done ${_shortDate(task.lastCompletedOn!)}'].join(' · '),
                      style: AppTextStyles.body(size: 12),
                    ),
                    if (task.instructions.isNotEmpty) ...[
                      const SizedBox(height: 6),
                      Text(task.instructions, style: AppTextStyles.body(size: 13, color: AppColors.textDark)),
                    ],
                  ],
                ),
              ),
            ],
          ),
          if (task.content != null) ...[
            const SizedBox(height: 10),
            TaskContentLink(content: task.content!),
          ],
        ],
      ),
    );
  }
}

/// A goal with its weekly progress bar and tasks.
class CareGoalCard extends StatelessWidget {
  const CareGoalCard({super.key, required this.goal});
  final CareGoal goal;

  @override
  Widget build(BuildContext context) {
    final week = goal.adherence.week;
    final tasks = goal.activeTasks;
    final statusLabel = switch (goal.status) { 'achieved' => 'Achieved', 'dropped' => 'Stopped', _ => null };
    return Container(
      margin: const EdgeInsets.only(bottom: 12),
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(color: goal.isActive ? Colors.white : AppColors.cardBackground, borderRadius: BorderRadius.circular(20)),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(goalCategoryIcon(goal.category), size: 18, color: AppColors.accentDeep),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  [goalCategoryLabel(goal.category), if (goal.targetDate != null) 'by ${_shortDate(goal.targetDate!)}'].where((s) => s.isNotEmpty).join(' · ').toUpperCase(),
                  style: AppTextStyles.label(),
                ),
              ),
              if (statusLabel != null)
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                  decoration: BoxDecoration(color: AppColors.chipUnselected, borderRadius: BorderRadius.circular(12)),
                  child: Text(statusLabel, style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w600, color: AppColors.chipTextUnselected)),
                ),
            ],
          ),
          const SizedBox(height: 6),
          Text(goal.title, style: AppTextStyles.heading(size: 20)),
          if (goal.description.isNotEmpty) ...[
            const SizedBox(height: 4),
            Text(goal.description, style: AppTextStyles.body(size: 13)),
          ],
          if (goal.isActive) ...[
            const SizedBox(height: 12),
            if (week == null)
              Text('Progress shows once a repeating task is due.', style: AppTextStyles.body(size: 12))
            else ...[
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Text('Last 7 days', style: AppTextStyles.body(size: 12)),
                  Text('$week%', style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: AppColors.textDark)),
                ],
              ),
              const SizedBox(height: 6),
              ClipRRect(
                borderRadius: BorderRadius.circular(6),
                child: LinearProgressIndicator(
                  value: week / 100,
                  minHeight: 8,
                  backgroundColor: AppColors.progressTrack,
                  valueColor: const AlwaysStoppedAnimation(AppColors.progressActive),
                ),
              ),
            ],
            if (tasks.isNotEmpty) ...[
              const SizedBox(height: 14),
              for (final t in tasks)
                Padding(
                  padding: const EdgeInsets.only(bottom: 10),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          Icon(t.isChecked ? Icons.check_circle : Icons.radio_button_unchecked, size: 16, color: t.isChecked ? AppColors.progressActive : AppColors.textMuted),
                          const SizedBox(width: 8),
                          Expanded(child: Text(t.title, style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: AppColors.textDark))),
                          Text(t.scheduleLabel, style: AppTextStyles.body(size: 11)),
                        ],
                      ),
                      if (t.content != null) ...[
                        const SizedBox(height: 6),
                        Padding(padding: const EdgeInsets.only(left: 24), child: TaskContentLink(content: t.content!)),
                      ],
                    ],
                  ),
                ),
            ],
          ],
        ],
      ),
    );
  }
}

/// The plan's own layout: who set it, today's tasks, a goal with its bar.
class CarePlanSkeleton extends StatelessWidget {
  const CarePlanSkeleton({super.key});

  @override
  Widget build(BuildContext context) {
    // Different lengths, so the rows read as text and not as bars.
    Widget task(double title, double line) => SkeletonCard(
          radius: 18,
          padding: 14,
          gap: 10,
          child: Row(
            children: [
              const SkeletonBox(height: 28, circle: true),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    FractionallySizedBox(widthFactor: title, child: const SkeletonBox(height: 14, radius: 7)),
                    const SizedBox(height: 9),
                    FractionallySizedBox(widthFactor: line, child: const SkeletonBox(height: 10, radius: 5)),
                  ],
                ),
              ),
            ],
          ),
        );

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Shimmer(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const SkeletonCard(
                padding: 18,
                gap: 24,
                child: Row(
                  children: [
                    SkeletonBox(height: 48, circle: true),
                    SizedBox(width: 14),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          FractionallySizedBox(widthFactor: 0.7, child: SkeletonBox(height: 14, radius: 7)),
                          SizedBox(height: 9),
                          SkeletonBox(height: 10, radius: 5),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
              const Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [SkeletonBox(width: 56, height: 11), SkeletonBox(width: 76, height: 11)],
              ),
              const SizedBox(height: 14),
              task(0.65, 0.4),
              task(0.5, 0.55),
              task(0.75, 0.45),
              const SizedBox(height: 14),
              const SkeletonBox(width: 56, height: 11),
              const SizedBox(height: 14),
              const SkeletonCard(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    SkeletonBox(width: 110, height: 10),
                    SizedBox(height: 12),
                    FractionallySizedBox(widthFactor: 0.75, child: SkeletonBox(height: 20)),
                    SizedBox(height: 18),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [SkeletonBox(width: 70, height: 10), SkeletonBox(width: 32, height: 10)],
                    ),
                    SizedBox(height: 8),
                    SkeletonBox(height: 8, radius: 6),
                  ],
                ),
              ),
            ],
          ),
        ),
        const SlowServerNote(),
      ],
    );
  }
}

/// "Mark done" sheet: yesterday toggle, optional note (10–500), difficulty 1–5.
class MarkDoneSheet extends StatefulWidget {
  const MarkDoneSheet({super.key, required this.task});
  final CareTask task;

  @override
  State<MarkDoneSheet> createState() => _MarkDoneSheetState();
}

class _MarkDoneSheetState extends State<MarkDoneSheet> {
  static const _difficulty = ['Very easy', 'Easy', 'Okay', 'Hard', 'Very hard'];

  final _note = TextEditingController();
  bool _yesterday = false;
  int? _level;
  bool _saving = false;
  String? _noteError;
  String? _error;

  @override
  void dispose() {
    _note.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    final note = Validators.normalizeMultiline(_note.text);
    final noteError = Validators.freeText(note, label: 'Note', min: 10, max: 500);
    if (noteError != null) {
      setState(() => _noteError = noteError);
      return;
    }
    setState(() {
      _saving = true;
      _noteError = null;
      _error = null;
    });
    final error = await context.read<CarePlanProvider>().markDone(widget.task, yesterday: _yesterday, note: note, difficulty: _level);
    if (!mounted) return;
    if (error == null) {
      Navigator.of(context).pop(true);
    } else {
      setState(() {
        _saving = false;
        _error = error;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: EdgeInsets.only(bottom: MediaQuery.of(context).viewInsets.bottom),
      child: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.fromLTRB(24, 20, 24, 20),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text('MARK DONE', style: AppTextStyles.label()),
              const SizedBox(height: 6),
              Text(widget.task.title, style: AppTextStyles.heading(size: 22)),
              const SizedBox(height: 12),
              SwitchListTile(
                key: const ValueKey('yesterday'),
                contentPadding: EdgeInsets.zero,
                value: _yesterday,
                onChanged: _saving ? null : (v) => setState(() => _yesterday = v),
                title: const Text('I did this yesterday', style: TextStyle(fontWeight: FontWeight.w600, color: AppColors.textDark)),
              ),
              const SizedBox(height: 8),
              TextField(
                key: const ValueKey('note'),
                controller: _note,
                enabled: !_saving,
                maxLength: 500,
                minLines: 2,
                maxLines: 4,
                decoration: InputDecoration(
                  labelText: 'Note (optional)',
                  helperText: 'Your psychologist can read this',
                  errorText: _noteError,
                  filled: true,
                  fillColor: Colors.white,
                  border: OutlineInputBorder(borderRadius: BorderRadius.circular(14)),
                ),
              ),
              const SizedBox(height: 8),
              Text('How hard was it? (optional)', style: AppTextStyles.body(size: 13, color: AppColors.textDark)),
              const SizedBox(height: 8),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: [
                  for (var i = 1; i <= 5; i++)
                    GestureDetector(
                      key: ValueKey('difficulty-$i'),
                      onTap: _saving ? null : () => setState(() => _level = _level == i ? null : i),
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                        decoration: BoxDecoration(
                          color: _level == i ? AppColors.chipSelected : AppColors.chipUnselected,
                          borderRadius: BorderRadius.circular(20),
                        ),
                        child: Text(
                          '$i · ${_difficulty[i - 1]}',
                          style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: _level == i ? Colors.white : AppColors.chipTextUnselected),
                        ),
                      ),
                    ),
                ],
              ),
              if (_error != null) ...[
                const SizedBox(height: 12),
                Text(_error!, style: AppTextStyles.body(size: 13, color: AppColors.sos)),
              ],
              const SizedBox(height: 18),
              SizedBox(
                width: double.infinity,
                height: 52,
                child: ElevatedButton(
                  key: const ValueKey('save-done'),
                  onPressed: _saving ? null : _save,
                  style: ElevatedButton.styleFrom(
                    backgroundColor: AppColors.primaryDark,
                    foregroundColor: Colors.white,
                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
                  ),
                  child: _saving
                      ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                      : const Text('Mark done', style: TextStyle(fontWeight: FontWeight.w700)),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
