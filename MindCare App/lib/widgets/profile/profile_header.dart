import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../models/profile_data.dart';
import '../common/skeleton.dart';
import '../motion/drift_band.dart';
import '../motion/motion.dart';
import 'profile_widgets.dart';

/// "0 days", "1 day", "2 days".
String daysLabel(int n) => n == 1 ? '1 day' : '$n days';

class ProfileHeader extends StatelessWidget {
  const ProfileHeader({
    super.key,
    required this.name,
    this.gender,
    this.loading = false,
    this.photoUrl,
    this.onPhotoTap,
    this.joinedInfo,
    required this.levelBadge,
    required this.streak,
    required this.sessions,
    this.exercises,
    this.statsLoading = false,
  });

  /// The level and the three numbers are on their way.
  final bool statsLoading;

  final String name;
  final Gender? gender;

  /// The profile is on its way: the photo shimmers until it arrives.
  final bool loading;
  final String? photoUrl;
  final VoidCallback? onPhotoTap;
  final String? joinedInfo;
  final String levelBadge;
  final int streak;
  final int sessions;

  /// Null while the backend has no exercise count.
  final int? exercises;

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        DriftBand(
          colors: const [AppColors.primaryDark, AppColors.progressActive, Color(0xFFCD5813)],
          orbs: const [AppColors.moodContent, AppColors.accent, AppColors.accentDeep],
          child: Row(
            children: [
              BreathingGlow(
                color: AppColors.accent,
                child: ProfilePhoto(photoUrl: photoUrl, gender: gender, size: 76, busy: loading, onTap: onPhotoTap),
              ),
              const SizedBox(width: 16),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(name, style: AppTextStyles.heading(size: 24).copyWith(color: Colors.white)),
                    if (joinedInfo != null) ...[
                      const SizedBox(height: 4),
                      Text(joinedInfo!, style: AppTextStyles.body(size: 13, color: Colors.white70)),
                    ],
                    const SizedBox(height: 10),
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                      decoration: BoxDecoration(color: AppColors.insightSunBg, borderRadius: BorderRadius.circular(20)),
                      child: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          const Icon(Icons.stars, size: 13, color: AppColors.textDark),
                          const SizedBox(width: 5),
                          if (statsLoading) const Shimmer(child: SkeletonBox(width: 96, height: 12, radius: 6)) else Flexible(child: Text(levelBadge, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: AppColors.textDark))),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
        const SizedBox(height: 14),
        Row(
          children: [
            Expanded(
              child: _StatPill(loading: statsLoading, icon: Icons.local_fire_department, color: AppColors.sos, value: streak, format: daysLabel, label: 'streak'),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: _StatPill(loading: statsLoading, icon: Icons.forum_outlined, color: AppColors.accentDeep, value: sessions, label: 'sessions'),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: _StatPill(loading: statsLoading, icon: Icons.self_improvement, color: AppColors.progressActive, value: exercises, label: 'exercises'),
            ),
          ],
        ),
      ],
    );
  }
}

class _StatPill extends StatelessWidget {
  const _StatPill({required this.icon, required this.color, required this.value, required this.label, this.format, this.loading = false});
  final bool loading;
  final IconData icon;
  final Color color;
  final int? value;
  final String label;
  final String Function(int)? format;

  @override
  Widget build(BuildContext context) {
    return PressScale(
      radius: 18,
      tint: color,
      child: Container(
        width: double.infinity,
        padding: const EdgeInsets.symmetric(vertical: 14, horizontal: 6),
        decoration: BoxDecoration(
          gradient: LinearGradient(begin: Alignment.topCenter, end: Alignment.bottomCenter, colors: [Color.lerp(Colors.white, color, 0.16)!, Colors.white]),
          borderRadius: BorderRadius.circular(18),
        ),
        child: Column(
          children: [
            FloatBob(distance: 3, child: Icon(icon, size: 20, color: color)),
            const SizedBox(height: 6),
            FittedBox(
              fit: BoxFit.scaleDown,
              child: loading
                  ? const Shimmer(child: SkeletonBox(width: 44, height: 22, radius: 6))
                  : value == null
                  ? Text('—', style: AppTextStyles.body(size: 20, color: AppColors.textDark, weight: FontWeight.w700))
                  : CountUp(
                      value: value!,
                      format: format,
                      style: AppTextStyles.body(size: 20, color: AppColors.textDark, weight: FontWeight.w700),
                    ),
            ),
            const SizedBox(height: 2),
            Text(label, style: AppTextStyles.body(size: 12)),
          ],
        ),
      ),
    );
  }
}
