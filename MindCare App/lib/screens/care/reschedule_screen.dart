import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../providers/therapy_provider.dart';
import '../../widgets/care/day_chip.dart';
import '../../widgets/care/slot_tile.dart';
import '../../widgets/common/async_view.dart';
import '../../widgets/common/primary_button.dart';

/// The backend can't move a session yet, so the request button stays off.
class RescheduleScreen extends StatefulWidget {
  const RescheduleScreen({super.key});

  @override
  State<RescheduleScreen> createState() => _RescheduleScreenState();
}

class _RescheduleScreenState extends State<RescheduleScreen> {
  int _dayIndex = 0;

  @override
  Widget build(BuildContext context) {
    return AsyncView<void>(
      load: () => context.read<TherapyProvider>().loadSchedule(),
      builder: (context, _, __) => _buildBody(context),
    );
  }

  Widget _buildBody(BuildContext context) {
    final provider = context.watch<TherapyProvider>();
    final weekDays = TherapyProvider.weekDays;
    final slots = provider.availabilityFor(weekDays[_dayIndex].day);

    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: Column(
          children: [
            Expanded(
              child: ListView(
                padding: const EdgeInsets.fromLTRB(24, 8, 24, 20),
                children: [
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
                    provider.nextConfirmedLabel == null ? 'No confirmed session yet.' : 'Currently: ${provider.nextConfirmedLabel}',
                    style: AppTextStyles.body(),
                  ),
                  const SizedBox(height: 4),
                  Text('Pick a new day and time.', style: AppTextStyles.heading(size: 22)),
                  const SizedBox(height: 8),
                  Text('Moving a session is not available yet. To change the time, cancel it and request a new one.', style: AppTextStyles.body(size: 13)),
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
                        onTap: () => setState(() => _dayIndex = index),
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
                      children: [for (final slot in slots) SlotTile(slot: slot, selected: false, onTap: () {})],
                    ),
                ],
              ),
            ),
            const Padding(
              padding: EdgeInsets.fromLTRB(24, 0, 24, 20),
              child: PrimaryButton(label: 'Rescheduling not available yet', icon: null, onPressed: null),
            ),
          ],
        ),
      ),
    );
  }
}
