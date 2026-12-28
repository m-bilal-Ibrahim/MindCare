import 'package:flutter/material.dart';
import '../../core/theme/app_colors.dart';
import '../motion/motion.dart';
import '../../models/therapy_data.dart';

class SlotTile extends StatelessWidget {
  const SlotTile({super.key, required this.slot, required this.selected, required this.onTap});
  final ScheduleSlot slot;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final isOff = slot.status == 'off';
    final isBooked = slot.status == 'booked';
    final isFree = slot.status == 'free';

    Color background = Colors.white;
    Color textColor = AppColors.textDark;
    if (selected) {
      background = AppColors.progressActive;
      textColor = Colors.white;
    } else if (isBooked || isOff) {
      textColor = AppColors.textMuted;
    }

    return PressScale(
      onTap: isFree ? onTap : null,
      radius: 16,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 260),
        curve: Motion.easeOut,
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 16),
        decoration: BoxDecoration(
          color: background,
          borderRadius: BorderRadius.circular(16),
          border: isOff ? Border.all(color: AppColors.border) : null,
        ),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Flexible(child: FittedBox(fit: BoxFit.scaleDown, child: Text(slot.time, style: TextStyle(fontWeight: FontWeight.w600, color: textColor)))),
            const SizedBox(width: 6),
            if (selected)
              const Icon(Icons.check_circle, size: 18, color: Colors.white)
            else
              Text(slot.status, style: const TextStyle(fontSize: 12, color: AppColors.textMuted)),
          ],
        ),
      ),
    );
  }
}