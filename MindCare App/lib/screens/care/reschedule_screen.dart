import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../widgets/motion/motion.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/app_feedback.dart';
import '../../providers/therapy_provider.dart';
import '../../widgets/care/day_chip.dart';
import '../../widgets/care/slot_tile.dart';
import '../../widgets/common/async_view.dart';
import '../../widgets/common/page_skeletons.dart';
import '../../widgets/common/primary_button.dart';

/// Moves [session], or the next confirmed one when none is given.
class RescheduleScreen extends StatefulWidget {
  const RescheduleScreen({super.key, this.session});
  final Map<String, dynamic>? session;

  @override
  State<RescheduleScreen> createState() => _RescheduleScreenState();
}

class _RescheduleScreenState extends State<RescheduleScreen> {
  int _dayIndex = 0;
  String? _picked;
  bool _saving = false;

  Future<void> _move(int id) async {
    setState(() => _saving = true);
    final navigator = Navigator.of(context);
    final therapy = context.read<TherapyProvider>();
    final ok = await runAction(context, () => therapy.rescheduleSession(id, _picked!), success: 'New time requested. Your psychologist will confirm it.');
    if (!mounted) return;
    if (ok) {
      navigator.pop();
    } else {
      setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return AsyncView<void>(
      page: true,
      title: 'RESCHEDULE',
      skeleton: const ScheduleSkeleton(reschedule: true),
      load: () => context.read<TherapyProvider>().loadSchedule(),
      builder: (context, _, __) => _buildBody(context),
    );
  }

  Widget _buildBody(BuildContext context) {
    final provider = context.watch<TherapyProvider>();
    final weekDays = TherapyProvider.weekDays;
    final slots = provider.availabilityFor(weekDays[_dayIndex].day);
    final session = widget.session ?? provider.nextConfirmed;
    final current = session == null ? null : sessionTimeLabel(session['starts_at'] as String);

    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: Column(
          children: [
            Expanded(
              child: ListView(
                padding: const EdgeInsets.fromLTRB(24, 8, 24, 20),
                children: cascade([
                  Row(
                    children: [
                      IconButton(
                        onPressed: () => Navigator.of(context).maybePop(),
                        icon: const Icon(Icons.close, color: AppColors.textDark),
                      ),
                      const Expanded(
                        child: Text(
                          'RESCHEDULE',
                          textAlign: TextAlign.center,
                          style: TextStyle(letterSpacing: 1, color: AppColors.textLabel, fontWeight: FontWeight.w600, fontSize: 12),
                        ),
                      ),
                      const SizedBox(width: 48),
                    ],
                  ),
                  const SizedBox(height: 8),
                  Text(
                    current == null ? 'No session to move.' : 'Currently: $current',
                    style: AppTextStyles.body(),
                  ),
                  const SizedBox(height: 4),
                  Text('Pick a new day and time.', style: AppTextStyles.heading(size: 22)),
                  const SizedBox(height: 8),
                  Text('A confirmed session can be moved 24 hours or more ahead. Your psychologist confirms the new time.', style: AppTextStyles.body(size: 13)),
                  const SizedBox(height: 20),
                  SizedBox(
                    height: 74,
                    child: ListView.builder(
                      scrollDirection: Axis.horizontal,
                      itemCount: weekDays.length,
                      itemBuilder: (context, index) => DayChip(
                        label: weekDays[index].label,
                        date: weekDays[index].date,
                        selected: index == _dayIndex,
                        onTap: () => setState(() {
                          _dayIndex = index;
                          _picked = null;
                        }),
                      ),
                    ),
                  ),
                  const SizedBox(height: 20),
                  Text('AVAILABILITY', style: AppTextStyles.label()),
                  const SizedBox(height: 12),
                  if (slots.isEmpty)
                    Container(
                      padding: const EdgeInsets.all(18),
                      decoration: BoxDecoration(color: AppColors.cardBackground, borderRadius: BorderRadius.circular(18)),
                      child: Text('No open times shown for this day.', style: AppTextStyles.body(size: 13)),
                    )
                  else
                    GridView.count(
                      crossAxisCount: 2,
                      shrinkWrap: true,
                      physics: const NeverScrollableScrollPhysics(),
                      mainAxisSpacing: 10,
                      crossAxisSpacing: 10,
                      childAspectRatio: 2.6,
                      children: [for (final slot in slots) SlotTile(slot: slot, selected: _picked == slot.iso, onTap: () => setState(() => _picked = slot.iso))],
                    ),
                ]),
              ),
            ),
            Padding(
              padding: const EdgeInsets.fromLTRB(24, 0, 24, 20),
              child: PrimaryButton(
                label: 'Request new time',
                icon: null,
                loading: _saving,
                onPressed: _picked == null || session == null ? null : () => _move(session['id'] as int),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
