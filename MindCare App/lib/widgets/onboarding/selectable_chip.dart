import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';
import '../motion/motion.dart';

class SelectableChip extends StatelessWidget {
  const SelectableChip({super.key, required this.label, required this.selected, required this.onTap, this.index = 0});
  final int index;
  final String label;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    // Pops in one after another; picking one springs it and slides in a tick.
    return Reveal(
      index: index,
      step: 35,
      distance: 10,
      child: PressScale(
        onTap: onTap,
        radius: 30,
        tint: AppColors.chipSelected,
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 260),
          curve: Motion.easeOut,
          padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 12),
          decoration: BoxDecoration(
            color: selected ? AppColors.chipSelected : AppColors.chipUnselected,
            borderRadius: BorderRadius.circular(30),
            boxShadow: [
              BoxShadow(
                color: AppColors.chipSelected.withValues(alpha: selected ? 0.35 : 0),
                blurRadius: 12,
                offset: const Offset(0, 4),
              ),
            ],
          ),
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              AnimatedSize(
                duration: const Duration(milliseconds: 260),
                curve: Motion.easeOut,
                child: selected
                    ? const Padding(
                        padding: EdgeInsets.only(right: 6),
                        child: Icon(Icons.check_rounded, size: 16, color: Colors.white),
                      )
                    : const SizedBox.shrink(),
              ),
              Text(
                label,
                style: TextStyle(color: selected ? Colors.white : AppColors.chipTextUnselected, fontWeight: FontWeight.w600, fontSize: 14),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
