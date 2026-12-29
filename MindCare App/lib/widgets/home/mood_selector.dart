import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/theme/app_colors.dart';
import '../../main.dart';
import '../../screens/sos/sos_screen.dart';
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
          onTap: () async {
            final messenger = ScaffoldMessenger.of(context);
            final navigator = Navigator.of(context);
            final checkin = context.read<CheckinProvider>();
            final error = await checkin.selectDailyMood(mood.id);
            if (error == null && checkin.selectedDailyMoodId != mood.id) return; // another mood was tapped since
            messenger.hideCurrentSnackBar();
            if (error != null) {
              messenger.showSnackBar(SnackBar(content: Text(error)));
              return;
            }
            // A low mood always gets a way to the helplines.
            final low = CheckinProvider.moodValue(mood.id) <= 2;
            messenger.showSnackBar(SnackBar(
              content: Text(low ? 'Check-in saved. Help is here if you need it.' : 'Check-in saved.'),
              action: low ? SnackBarAction(label: 'Helplines', onPressed: () => navigator.push(MaterialPageRoute(builder: (_) => const MobileFrame(child: SosScreen())))) : null,
            ));
          },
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
