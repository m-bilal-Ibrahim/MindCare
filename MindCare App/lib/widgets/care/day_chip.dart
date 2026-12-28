import 'package:flutter/material.dart';
import '../../core/theme/app_colors.dart';
import '../motion/motion.dart';

class DayChip extends StatelessWidget {
  const DayChip({super.key, required this.label, required this.date, required this.selected, required this.onTap, this.hasTimes = false});
  final String label;
  final int date;
  final bool selected;
  final VoidCallback onTap;

  /// Shows a dot: this day has free times.
  final bool hasTimes;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      button: true,
      selected: selected,
      hint: hasTimes ? 'Has open times' : null,
      child: PressScale(
      onTap: onTap,
      wash: false,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 280),
        curve: Motion.easeOut,
        width: 56,
        padding: const EdgeInsets.symmetric(vertical: 9),
        margin: const EdgeInsets.only(right: 8),
        decoration: BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
            colors: selected ? const [AppColors.progressActive, AppColors.primaryDark] : const [Colors.white, Colors.white],
          ),
          borderRadius: BorderRadius.circular(16),
        ),
        child: Column(
          children: [
            Text(label, style: TextStyle(fontSize: 12, color: selected ? Colors.white70 : AppColors.textMuted)),
            const SizedBox(height: 4),
            Text(
              '$date',
              style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700, color: selected ? Colors.white : AppColors.textDark),
            ),
            const SizedBox(height: 4),
            Container(
              width: 6,
              height: 6,
              decoration: BoxDecoration(color: hasTimes ? AppColors.moodHopeful : Colors.transparent, shape: BoxShape.circle),
            ),
          ],
        ),
      ),
      ),
    );
  }
}