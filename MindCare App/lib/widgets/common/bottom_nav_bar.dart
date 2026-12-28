import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';

class _NavItem {
  const _NavItem(this.icon, this.selectedIcon, this.label);
  final IconData icon;
  final IconData selectedIcon;
  final String label;
}

class BottomNavBar extends StatelessWidget {
  const BottomNavBar({super.key, required this.currentIndex, required this.onTap});

  final int currentIndex;
  final ValueChanged<int> onTap;

  static const _items = [
    _NavItem(Icons.home_outlined, Icons.home, 'Home'),
    _NavItem(Icons.terrain_outlined, Icons.terrain, 'Care'),
    _NavItem(Icons.monitor_heart_outlined, Icons.monitor_heart, 'Pulse'),
    _NavItem(Icons.groups_outlined, Icons.groups, 'Circles'),
    _NavItem(Icons.person_outline, Icons.person, 'Me'),
  ];

  @override
  Widget build(BuildContext context) {
    return Material(
      color: Colors.white,
      child: Container(
        padding: const EdgeInsets.only(top: 8),
        decoration: const BoxDecoration(border: Border(top: BorderSide(color: AppColors.border, width: 1))),
        child: SafeArea(
          top: false,
          child: SizedBox(
            height: 56,
            child: Row(
              children: [
                for (final (i, item) in _items.indexed) Expanded(child: _Tab(item: item, selected: i == currentIndex, onTap: () => onTap(i))),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// The selected tab's icon pops into an orange pill; hovering previews it.
class _Tab extends StatefulWidget {
  const _Tab({required this.item, required this.selected, required this.onTap});
  final _NavItem item;
  final bool selected;
  final VoidCallback onTap;

  @override
  State<_Tab> createState() => _TabState();
}

class _TabState extends State<_Tab> {
  bool _hover = false;

  @override
  Widget build(BuildContext context) {
    final selected = widget.selected;
    const quick = Duration(milliseconds: 280);
    return InkWell(
      onTap: widget.onTap,
      onHover: (v) => setState(() => _hover = v),
      hoverColor: Colors.transparent,
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          AnimatedContainer(
            duration: quick,
            curve: Curves.easeOutCubic,
            width: selected ? 50 : 36,
            height: 30,
            decoration: BoxDecoration(
              color: selected ? AppColors.progressActive : AppColors.progressActive.withValues(alpha: _hover ? 0.12 : 0),
              borderRadius: BorderRadius.circular(16),
            ),
            child: AnimatedScale(
              scale: selected || _hover ? 1.08 : 1,
              duration: quick,
              curve: Curves.easeOutBack,
              child: Icon(selected ? widget.item.selectedIcon : widget.item.icon, color: selected ? Colors.white : AppColors.textMuted, size: 21),
            ),
          ),
          const SizedBox(height: 3),
          AnimatedDefaultTextStyle(
            duration: quick,
            style: DefaultTextStyle.of(context).style.copyWith(
              color: selected ? AppColors.textDark : AppColors.textMuted,
              fontSize: 11,
              fontWeight: selected ? FontWeight.w700 : FontWeight.w500,
            ),
            child: Text(widget.item.label),
          ),
        ],
      ),
    );
  }
}
