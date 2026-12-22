import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/theme/app_colors.dart';
import '../../providers/checkin_provider.dart';
import '../motion/motion.dart';

class MoodSelector extends StatelessWidget {
  const MoodSelector({super.key});

  @override
  Widget build(BuildContext context) {
    final provider = context.watch<CheckinProvider>();
    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: CheckinProvider.dailyMoods.asMap().entries.map((e) {
        final mood = e.value;
        final selected = provider.selectedDailyMoodId == mood.id;
        return PressScale(
          wash: false,
          tint: mood.color,
          onTap: () => context.read<CheckinProvider>().selectDailyMood(mood.id),
          child: Column(
            children: [
              MoodOrb(color: mood.color, selected: selected, phase: e.key),
              const SizedBox(height: 8),
              Text(
                mood.label,
                style: TextStyle(fontSize: 12, color: AppColors.textDark, fontWeight: selected ? FontWeight.w700 : FontWeight.w500),
              ),
            ],
          ),
        );
      }).toList(),
    );
  }
}
