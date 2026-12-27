import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../providers/checkin_provider.dart';
import '../motion/motion.dart';

class MoodSelector extends StatelessWidget {
  const MoodSelector({super.key});

  Future<void> _select(BuildContext context, String id) async {
    final messenger = ScaffoldMessenger.of(context);
    final error = await context.read<CheckinProvider>().selectDailyMood(id);
    if (error != null) messenger.showSnackBar(SnackBar(content: Text("Your mood wasn't saved. $error")));
  }

  @override
  Widget build(BuildContext context) {
    final provider = context.watch<CheckinProvider>();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: CheckinProvider.dailyMoods.asMap().entries.map((e) {
            final mood = e.value;
            final selected = provider.selectedDailyMoodId == mood.id;
            return PressScale(
              wash: false,
              tint: mood.color,
              onTap: () => _select(context, mood.id),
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
        ),
        if (provider.dailyMoodSaved) ...[
          const SizedBox(height: 14),
          Text('Saved for today. If you have a psychologist here, they can see it.', style: AppTextStyles.body(size: 12)),
        ],
      ],
    );
  }
}
