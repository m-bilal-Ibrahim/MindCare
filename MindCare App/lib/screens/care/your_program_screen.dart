import '../../widgets/motion/motion.dart';
import '../../widgets/motion/page_band.dart';
import '../../main.dart';
import 'past_programs_screen.dart';
import 'request_change_screen.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../core/services/share_service.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../models/care_plan_data.dart';
import '../../providers/care_plan_provider.dart';
import '../../widgets/care/care_plan_widgets.dart';
import '../../widgets/common/sos_button.dart';
import '../../widgets/wellness/wellness_widgets.dart';

/// "My care plan": today's tasks with a done checkbox, goals with progress,
/// and older plans read-only. [planId] opens a specific plan (e.g. from a
/// `care_plan_updated` notification, whose `target_id` is the plan id).
class YourProgramScreen extends StatefulWidget {
  const YourProgramScreen({super.key, this.planId});
  final int? planId;

  @override
  State<YourProgramScreen> createState() => _YourProgramScreenState();
}

class _YourProgramScreenState extends State<YourProgramScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) context.read<CarePlanProvider>().load(planId: widget.planId);
    });
  }

  Future<void> _markDone(CareTask task) async {
    final done = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      backgroundColor: AppColors.background,
      shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(24))),
      builder: (_) => ChangeNotifierProvider.value(value: context.read<CarePlanProvider>(), child: MarkDoneSheet(task: task)),
    );
    if (done == true && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Marked "${task.title}" done.')));
    }
  }

  Future<void> _undo(CareTask task) async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (d) => AlertDialog(
        backgroundColor: AppColors.background,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
        title: const Text('Not done after all?', style: TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark)),
        content: Text('This removes today\'s tick for "${task.title}", with its note.', style: AppTextStyles.body(size: 14)),
        actions: [
          TextButton(onPressed: () => Navigator.pop(d, false), child: const Text('Keep it', style: TextStyle(color: AppColors.textMuted))),
          TextButton(onPressed: () => Navigator.pop(d, true), child: const Text('Undo', style: TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark))),
        ],
      ),
    );
    if (ok != true || !mounted) return;
    final error = await context.read<CarePlanProvider>().undoToday(task);
    if (error != null && mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(error)));
  }

  void _showPlans(List<CarePlanSummary> plans, int? selected) {
    showModalBottomSheet(
      context: context,
      backgroundColor: AppColors.background,
      shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(24))),
      builder: (sheetContext) => SafeArea(
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: 12),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              for (final p in plans)
                ListTile(
                  leading: Icon(p.canTrack ? Icons.event_note_outlined : Icons.lock_outline, color: AppColors.textDark),
                  title: Text(p.psychologist.name, style: const TextStyle(fontWeight: FontWeight.w600, color: AppColors.textDark)),
                  subtitle: Text(
                    '${p.activeGoals} active goal${p.activeGoals == 1 ? '' : 's'}${p.canTrack ? '' : ' · read-only'}',
                    style: AppTextStyles.body(size: 12),
                  ),
                  trailing: p.id == selected ? const Icon(Icons.check, color: AppColors.progressActive) : null,
                  onTap: () {
                    Navigator.of(sheetContext).pop();
                    if (p.id != selected) context.read<CarePlanProvider>().open(p.id);
                  },
                ),
            ],
          ),
        ),
      ),
    );
  }

  void _showMoreOptions() {
    final provider = context.read<CarePlanProvider>();
    final plan = provider.plan.data;
    final plans = provider.plans.data ?? const [];
    showModalBottomSheet(
      context: context,
      backgroundColor: AppColors.background,
      shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(24))),
      builder: (sheetContext) {
        return SafeArea(
          child: Padding(
            padding: const EdgeInsets.symmetric(vertical: 12),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                if (plans.length > 1)
                  ListTile(
                    leading: const Icon(Icons.history, color: AppColors.textDark),
                    title: const Text('Other care plans', style: TextStyle(fontWeight: FontWeight.w600, color: AppColors.textDark)),
                    onTap: () {
                      Navigator.of(sheetContext).pop();
                      _showPlans(plans, provider.selectedId);
                    },
                  ),
                if (plan != null)
                  ListTile(
                    leading: const Icon(Icons.ios_share, color: AppColors.textDark),
                    title: const Text('Share with someone', style: TextStyle(fontWeight: FontWeight.w600, color: AppColors.textDark)),
                    onTap: () {
                      Navigator.of(sheetContext).pop();
                      final today = plan.todaysTasks;
                      ShareService.instance.shareText(
                        'My care plan on MindCare: ${today.where((t) => t.isChecked).length} of ${today.length} tasks done today.',
                        subject: 'My MindCare care plan',
                      );
                    },
                  ),
              ],
            ),
          ),
        );
      },
    );
  }

  List<Widget> _body(CarePlanProvider p) {
    final plans = p.plans;
    if (plans.error != null) {
      return [WellnessError(message: plans.error!, sessionExpired: plans.sessionExpired, onRetry: () => p.load())];
    }
    if (!plans.hasData) return const [CarePlanSkeleton()];
    if (plans.data!.isEmpty) {
      return const [
        WellnessMessage(
          icon: Icons.event_note_outlined,
          title: 'No care plan yet',
          body: 'Your psychologist builds your plan with you after your first session.',
        ),
      ];
    }
    final state = p.plan;
    if (state.error != null) {
      return [WellnessError(message: state.error!, sessionExpired: state.sessionExpired, onRetry: () => p.load())];
    }
    final plan = state.data;
    if (plan == null) return const [CarePlanSkeleton()];

    final today = plan.todaysTasks;
    final doneToday = today.where((t) => t.isChecked).length;
    return [
      _PsychologistCard(plan: plan, otherPlans: plans.data!.length > 1 ? () => _showPlans(plans.data!, p.selectedId) : null),
      if (!plan.canTrack) ...[
        const SizedBox(height: 12),
        Container(
          padding: const EdgeInsets.all(14),
          decoration: BoxDecoration(color: AppColors.infoBoxBackground, borderRadius: BorderRadius.circular(16)),
          child: Row(
            children: [
              const Icon(Icons.lock_outline, size: 18, color: AppColors.infoBoxText),
              const SizedBox(width: 10),
              Expanded(
                child: Text(
                  'This plan is read-only because care with ${plan.psychologist.name} has ended or is paused.',
                  style: AppTextStyles.body(size: 13, color: AppColors.infoBoxText),
                ),
              ),
            ],
          ),
        ),
      ],
      const SizedBox(height: 22),
      Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Text('TODAY', style: AppTextStyles.label()),
          if (today.isNotEmpty) Text('$doneToday of ${today.length} done', style: AppTextStyles.body(size: 13)),
        ],
      ),
      const SizedBox(height: 12),
      if (today.isEmpty)
        Container(
          padding: const EdgeInsets.all(18),
          decoration: BoxDecoration(color: AppColors.cardBackground, borderRadius: BorderRadius.circular(18)),
          child: Row(
            children: [
              const Icon(Icons.event_note_outlined, size: 20, color: AppColors.textMuted),
              const SizedBox(width: 12),
              Expanded(child: Text('Nothing scheduled for today.', style: AppTextStyles.body(size: 13))),
            ],
          ),
        ),
      for (final category in {for (final g in plan.activeGoals) if (today.any((t) => t.goalId == g.id)) g.category}) ...[
        CareCategoryHeader(category: category),
        for (final g in plan.activeGoals)
          if (g.category == category)
            for (final t in today)
              if (t.goalId == g.id) CareTaskTile(task: t, canTrack: plan.canTrack, onMarkDone: () => _markDone(t), onUndo: () => _undo(t)),
      ],
      const SizedBox(height: 22),
      Text('GOALS', style: AppTextStyles.label()),
      const SizedBox(height: 12),
      if (plan.goals.isEmpty) Text('No goals yet.', style: AppTextStyles.body(size: 13)),
      for (final g in plan.activeGoals) CareGoalCard(goal: g),
      for (final g in plan.closedGoals) CareGoalCard(goal: g),
      const SizedBox(height: 8),
      // "Request a change" (request_change_screen.dart) stays hidden until messaging exists.
      Row(
        children: [
          const Icon(Icons.lock_outline, size: 14, color: AppColors.textMuted),
          const SizedBox(width: 8),
          Expanded(child: Text('Only ${plan.psychologist.name} can change your plan.', style: AppTextStyles.body(size: 12))),
        ],
      ),
    ];
  }

  @override
  Widget build(BuildContext context) {
    final provider = context.watch<CarePlanProvider>();

    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: Stack(
          children: [
            ListView(
              padding: const EdgeInsets.fromLTRB(24, 8, 24, 130),
              children: cascade([
                Row(
                  children: [
                    IconButton(
                      onPressed: () => Navigator.of(context).maybePop(),
                      icon: const Icon(Icons.chevron_left, color: AppColors.textDark),
                    ),
                    const Expanded(
                      child: Text(
                        'CARE PLAN',
                        textAlign: TextAlign.center,
                        style: TextStyle(letterSpacing: 1, color: AppColors.textLabel, fontWeight: FontWeight.w600, fontSize: 12),
                      ),
                    ),
                    if (provider.plan.data == null && (provider.plans.data?.length ?? 0) < 2)
                      const SizedBox(width: 42)
                    else
                      Material(
                        color: Colors.transparent,
                        shape: const CircleBorder(),
                        clipBehavior: Clip.antiAlias,
                        child: InkWell(
                          onTap: _showMoreOptions,
                          child: const SizedBox(
                            width: 42,
                            height: 42,
                            child: Icon(Icons.more_horiz, color: AppColors.textDark),
                          ),
                        ),
                      ),
                  ],
                ),
                const SizedBox(height: 6),
                const PageBand(
                  title: 'Your care plan.',
                  subtitle: 'Small steps, set with your psychologist.',
                  colors: BandColors.plan,
                  icons: [Icons.eco_outlined, Icons.task_alt, Icons.wb_sunny_outlined],
                ),
                const SizedBox(height: 20),
                ..._body(provider),
                const SizedBox(height: 8),
                TextButton.icon(
                  onPressed: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => const MobileFrame(child: PastProgramsScreen()))),
                  icon: const Icon(Icons.history, size: 18, color: AppColors.textDark),
                  label: const Text('Past programs', style: TextStyle(color: AppColors.textDark, fontWeight: FontWeight.w600)),
                ),
              ]),
            ),
            const Positioned(right: 0, bottom: 24, child: SosButton()),
          ],
        ),
      ),
    );
  }
}

class _PsychologistCard extends StatelessWidget {
  const _PsychologistCard({required this.plan, this.otherPlans});
  final CarePlan plan;
  final VoidCallback? otherPlans;

  @override
  Widget build(BuildContext context) {
    final week = plan.adherence.week;
    return Container(
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(20)),
      child: Row(
        children: [
          CircleAvatar(
            radius: 24,
            backgroundColor: AppColors.progressActive,
            child: Text(plan.psychologist.initials, style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w700)),
          ),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('Set by ${plan.psychologist.name}', style: const TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark)),
                const SizedBox(height: 2),
                Text(
                  week == null ? 'Your psychologist reviews it with you in sessions.' : '$week% of tasks done in the last 7 days',
                  style: AppTextStyles.body(size: 12),
                ),
                if (plan.canTrack)
                  GestureDetector(
                    onTap: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => MobileFrame(child: RequestChangeScreen(therapistName: plan.psychologist.name)))),
                    child: Padding(
                      padding: const EdgeInsets.only(top: 6),
                      child: Text('Request a change →', style: AppTextStyles.body(size: 12, color: AppColors.textDark, weight: FontWeight.w600)),
                    ),
                  ),
                if (otherPlans != null)
                  GestureDetector(
                    onTap: otherPlans,
                    child: Padding(
                      padding: const EdgeInsets.only(top: 6),
                      child: Text('Other care plans →', style: AppTextStyles.body(size: 12, color: AppColors.textDark, weight: FontWeight.w600)),
                    ),
                  ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
