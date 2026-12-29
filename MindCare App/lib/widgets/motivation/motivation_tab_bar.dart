import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';

class MotivationTabBar extends StatelessWidget {
  const MotivationTabBar({super.key, required this.tabs, required this.selected, required this.onChanged});
  final List<String> tabs;
  final String selected;
  final ValueChanged<String> onChanged;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(4),
      decoration: BoxDecoration(color: AppColors.primaryDark, borderRadius: BorderRadius.circular(16)),
      child: Row(
        children: tabs.map((tab) {
          final isSelected = tab == selected;
          return Expanded(
            child: GestureDetector(
              onTap: () => onChanged(tab),
              behavior: HitTestBehavior.opaque,
              child: AnimatedContainer(
                duration: const Duration(milliseconds: 260),
                padding: const EdgeInsets.symmetric(vertical: 11),
                decoration: BoxDecoration(
                  color: isSelected ? AppColors.amber : AppColors.amber.withValues(alpha: 0),
                  borderRadius: BorderRadius.circular(12),
                ),
                alignment: Alignment.center,
                child: Text(
                  tab,
                  style: TextStyle(color: isSelected ? AppColors.textDark : Colors.white, fontWeight: isSelected ? FontWeight.w700 : FontWeight.w500, fontSize: 14),
                ),
              ),
            ),
          );
        }).toList(),
      ),
    );
  }
}