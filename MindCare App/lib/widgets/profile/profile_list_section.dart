import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';
import '../../models/account_data.dart';
import '../motion/motion.dart';

class ProfileListSection extends StatelessWidget {
  const ProfileListSection({super.key, required this.items, this.onItemTap});
  final List<ProfileListItem> items;
  final void Function(int index)? onItemTap;

  static const _tints = [AppColors.progressActive, AppColors.programThinking, AppColors.reflectGradientEnd, AppColors.moodLow, AppColors.sos];

  @override
  Widget build(BuildContext context) {
    // Material, not a coloured Container, so hover and ripple show on the rows.
    return Material(
      color: Colors.white,
      borderRadius: BorderRadius.circular(20),
      clipBehavior: Clip.antiAlias,
      child: Column(
        children: [
          for (final (i, item) in items.indexed) ...[
            _Row(item: item, tint: _tints[i % _tints.length], onTap: onItemTap == null ? null : () => onItemTap!(i)),
            if (item.showDivider) const Divider(height: 1, indent: 16, endIndent: 16, color: AppColors.border),
          ],
        ],
      ),
    );
  }
}

/// On hover or press the icon tile fills with its colour and the arrow slides.
class _Row extends StatefulWidget {
  const _Row({required this.item, required this.tint, required this.onTap});
  final ProfileListItem item;
  final Color tint;
  final VoidCallback? onTap;

  @override
  State<_Row> createState() => _RowState();
}

class _RowState extends State<_Row> {
  bool _hover = false;
  bool _down = false;

  @override
  Widget build(BuildContext context) {
    final item = widget.item;
    final active = _hover || _down;
    final move = active && !Motion.reduced(context);
    const quick = Duration(milliseconds: 220);

    return InkWell(
      onTap: widget.onTap,
      onHover: (v) => setState(() => _hover = v),
      onHighlightChanged: (v) => setState(() => _down = v),
      hoverColor: widget.tint.withValues(alpha: 0.07),
      splashColor: widget.tint.withValues(alpha: 0.16),
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 14, horizontal: 16),
        child: Row(
          children: [
            AnimatedScale(
              scale: move ? 1.12 : 1,
              duration: quick,
              curve: Curves.easeOutBack,
              child: AnimatedContainer(
                duration: quick,
                width: 36,
                height: 36,
                decoration: BoxDecoration(color: active ? widget.tint : widget.tint.withValues(alpha: 0.16), borderRadius: BorderRadius.circular(10)),
                child: Icon(item.icon, size: 17, color: active ? Colors.white : widget.tint),
              ),
            ),
            const SizedBox(width: 14),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(item.title, style: const TextStyle(fontWeight: FontWeight.w600, color: AppColors.textDark, fontSize: 14)),
                  if (item.subtitle != null) ...[
                    const SizedBox(height: 2),
                    Text(item.subtitle!, style: const TextStyle(fontSize: 12, color: AppColors.textMuted)),
                  ],
                ],
              ),
            ),
            if (item.trailing != null) ...[
              Text(item.trailing!, style: const TextStyle(fontSize: 13, color: AppColors.textMuted, fontWeight: FontWeight.w600)),
              const SizedBox(width: 6),
            ],
            AnimatedSlide(
              offset: Offset(move ? 0.25 : 0, 0),
              duration: quick,
              child: Icon(Icons.chevron_right, size: 18, color: active ? widget.tint : AppColors.textMuted),
            ),
          ],
        ),
      ),
    );
  }
}
