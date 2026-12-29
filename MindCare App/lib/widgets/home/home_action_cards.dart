import 'package:flutter/material.dart';

import '../common/skeleton.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../models/therapy_data.dart';
import '../motion/motion.dart';

class AidaListeningCard extends StatelessWidget {
  const AidaListeningCard({super.key, this.onTap});
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    return PressScale(
      onTap: onTap,
      tint: AppColors.infoBoxText,
      child: Container(
        width: double.infinity,
        padding: const EdgeInsets.all(18),
        clipBehavior: Clip.antiAlias, // keeps the ripples inside the card
        decoration: BoxDecoration(color: AppColors.infoBoxBackground, borderRadius: BorderRadius.circular(20)),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // Ripples spill past the icon without changing the card's layout.
            SizedBox(
              width: 34,
              height: 34,
              child: OverflowBox(
                maxWidth: 96,
                maxHeight: 96,
                child: RippleRings(
                  size: 96,
                  color: AppColors.primaryDark.withValues(alpha: 0.35),
                  child: BreathingGlow(
                    color: AppColors.primaryDark,
                    child: Container(
                      width: 34,
                      height: 34,
                      decoration: const BoxDecoration(color: AppColors.primaryDark, shape: BoxShape.circle),
                      child: const Icon(Icons.auto_awesome, color: Colors.white, size: 16),
                    ),
                  ),
                ),
              ),
            ),
            const SizedBox(height: 36),
            Text.rich(
              TextSpan(
                style: AppTextStyles.heading(size: 22),
                children: [
                  const TextSpan(text: 'Aida is\n'),
                  TextSpan(
                    text: 'listening',
                    style: AppTextStyles.heading(size: 22, style: FontStyle.italic),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 4),
            Text('your guide', style: AppTextStyles.body(size: 13)),
          ],
        ),
      ),
    );
  }
}

class AppointmentCard extends StatelessWidget {
  const AppointmentCard({super.key, this.session, this.onTap, this.loading = false});
  final bool loading;
  final UpcomingSession? session;
  final VoidCallback? onTap;

  static const _weekdays = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

  String _dueLabel(DateTime startsAt) {
    final now = DateTime.now();
    final days = DateTime(startsAt.year, startsAt.month, startsAt.day).difference(DateTime(now.year, now.month, now.day)).inDays;
    if (days <= 0) return 'TODAY';
    if (days == 1) return 'TOMORROW';
    return 'IN $days DAYS';
  }

  String _timeLabel(DateTime t) {
    final hour = t.hour % 12 == 0 ? 12 : t.hour % 12;
    final minute = t.minute.toString().padLeft(2, '0');
    final period = t.hour < 12 ? 'AM' : 'PM';
    return '${_weekdays[t.weekday - 1]} · $hour:$minute $period';
  }

  @override
  Widget build(BuildContext context) {
    final s = session;
    return PressScale(
      onTap: onTap,
      child: Container(
        width: double.infinity,
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(20)),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Icon(Icons.calendar_today_outlined, size: 18, color: AppColors.textDark),
            const SizedBox(height: 10),
            if (s == null && loading) ...[
              Text('NEXT SESSION', style: AppTextStyles.label()),
              const SizedBox(height: 8),
              const Shimmer(child: SkeletonLines(lines: 2)),
            ] else if (s == null) ...[
              Text('NEXT SESSION', style: AppTextStyles.label()),
              const SizedBox(height: 4),
              const Text(
                'None booked',
                style: TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark),
              ),
              Text('Tap to find a therapist', style: AppTextStyles.body(size: 12)),
            ] else ...[
              Text(_dueLabel(s.startsAt), style: AppTextStyles.label()),
              const SizedBox(height: 4),
              Text(
                _timeLabel(s.startsAt),
                style: const TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark),
              ),
              Text('${s.therapistName} · ${s.mode}', style: AppTextStyles.body(size: 12)),
            ],
          ],
        ),
      ),
    );
  }
}

class QuickBreathCard extends StatelessWidget {
  const QuickBreathCard({super.key, this.onTap});
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    return PressScale(
      onTap: onTap,
      child: Container(
        width: double.infinity,
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(color: AppColors.cardBackground, borderRadius: BorderRadius.circular(20)),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Icon(Icons.eco_outlined, size: 18, color: AppColors.textDark),
            const SizedBox(height: 10),
            Text('QUICK', style: AppTextStyles.label()),
            const SizedBox(height: 4),
            const Text(
              '3-min breath',
              style: TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark),
            ),
          ],
        ),
      ),
    );
  }
}

class ActionPillRow extends StatelessWidget {
  const ActionPillRow({super.key, this.onBreathTap, this.onReflectTap, this.onWellnessTap});
  final VoidCallback? onBreathTap;
  final VoidCallback? onReflectTap;
  final VoidCallback? onWellnessTap;

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        Expanded(
          child: _GradientPill(icon: Icons.air, label: 'Breathe', colors: const [AppColors.breathGradientStart, AppColors.breathGradientEnd], onTap: onBreathTap ?? () {}),
        ),
        const SizedBox(width: 12),
        Expanded(
          child: _GradientPill(icon: Icons.auto_stories_outlined, label: 'Reflect', colors: const [AppColors.reflectGradientStart, AppColors.reflectGradientEnd], onTap: onReflectTap ?? () {}),
        ),
        const SizedBox(width: 12),
        Expanded(
          child: _GradientPill(icon: Icons.spa_outlined, label: 'Wellness', colors: const [AppColors.accentDeep, Color(0xFF9B3909)], onTap: onWellnessTap ?? () {}),
        ),
      ],
    );
  }
}

class _GradientPill extends StatelessWidget {
  const _GradientPill({required this.icon, required this.label, required this.colors, required this.onTap});
  final IconData icon;
  final String label;
  final List<Color> colors;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return PressScale(
      onTap: onTap,
      radius: 18,
      tint: colors.last,
      child: Container(
        height: 92,
        width: double.infinity,
        padding: const EdgeInsets.symmetric(horizontal: 8),
        decoration: BoxDecoration(
          gradient: LinearGradient(colors: colors, begin: Alignment.topLeft, end: Alignment.bottomRight),
          borderRadius: BorderRadius.circular(18),
        ),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Container(
              width: 38,
              height: 38,
              decoration: BoxDecoration(color: Colors.white.withValues(alpha: 0.22), shape: BoxShape.circle),
              child: Icon(icon, color: Colors.white, size: 20),
            ),
            const SizedBox(height: 8),
            // One line always: shrinks on narrow phones or with large text.
            Flexible(
              child: FittedBox(
                fit: BoxFit.scaleDown,
                child: Text(
                  label,
                  maxLines: 1,
                  softWrap: false,
                  style: const TextStyle(color: Colors.white, fontSize: 14, fontWeight: FontWeight.w700),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
