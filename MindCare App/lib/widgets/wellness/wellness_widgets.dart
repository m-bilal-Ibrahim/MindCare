import 'package:cached_network_image/cached_network_image.dart';
import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../models/wellness_data.dart';
import '../common/skeleton.dart';
import '../motion/drift_band.dart';
import '../motion/motion.dart';

Color wellnessColor(WellnessCategory? c) => switch (c) {
  WellnessCategory.stressReduction => const Color(0xFF148A66),
  WellnessCategory.relaxation => const Color(0xFF1C82A0),
  WellnessCategory.exercise => const Color(0xFFC2571B),
  WellnessCategory.yoga => const Color(0xFFC2407A),
  WellnessCategory.mindfulness => const Color(0xFF6F5BD8),
  WellnessCategory.sleep => const Color(0xFF3559C7),
  WellnessCategory.nutrition => const Color(0xFFA66A0A),
  null => AppColors.progressActive,
};

IconData wellnessCategoryIcon(WellnessCategory c) => switch (c) {
  WellnessCategory.stressReduction => Icons.spa_outlined,
  WellnessCategory.relaxation => Icons.waves,
  WellnessCategory.exercise => Icons.directions_run,
  WellnessCategory.yoga => Icons.self_improvement,
  WellnessCategory.mindfulness => Icons.psychology_outlined,
  WellnessCategory.sleep => Icons.nightlight_outlined,
  WellnessCategory.nutrition => Icons.restaurant_outlined,
};

/// The coloured header of the wellness pages, with the kinds of content
/// floating beside the title.
class WellnessBand extends StatelessWidget {
  const WellnessBand({super.key, required this.title, required this.subtitle, this.saved = false});
  final String title;
  final String subtitle;
  final bool saved;

  @override
  Widget build(BuildContext context) {
    final icons = saved ? const [Icons.favorite, Icons.bookmark] : const [Icons.spa, Icons.air, Icons.self_improvement];
    return DriftBand(
      colors: saved ? const [Color(0xFF8E3B5E), Color(0xFFC2556B), Color(0xFFE08A5B)] : const [Color(0xFF14604F), Color(0xFF1C82A0), Color(0xFF6F5BD8)],
      orbs: const [AppColors.moodContent, AppColors.moodHopeful, Color(0xFFF58FB0)],
      padding: const EdgeInsets.fromLTRB(20, 22, 16, 22),
      child: Row(
        children: [
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(title, style: AppTextStyles.heading(size: 28).copyWith(color: Colors.white)),
                const SizedBox(height: 6),
                Text(subtitle, style: AppTextStyles.body(color: Colors.white.withValues(alpha: 0.88))),
              ],
            ),
          ),
          const SizedBox(width: 12),
          SizedBox(
            width: 84,
            height: 104,
            child: Stack(
              children: [
                for (final (i, icon) in icons.indexed)
                  Positioned(
                    left: i.isEven ? 0 : 38,
                    top: i * 30.0,
                    child: FloatBob(
                      distance: 6 + i * 2,
                      delay: Duration(milliseconds: 350 * i),
                      child: Container(
                        width: 44,
                        height: 44,
                        decoration: BoxDecoration(
                          color: Colors.white.withValues(alpha: 0.22),
                          shape: BoxShape.circle,
                          border: Border.all(color: Colors.white.withValues(alpha: 0.5)),
                        ),
                        child: Icon(icon, color: Colors.white, size: 21),
                      ),
                    ),
                  ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

IconData wellnessIcon(WellnessKind? k) => switch (k) {
  WellnessKind.article => Icons.menu_book_outlined,
  WellnessKind.practice => Icons.air,
  WellnessKind.routine => Icons.self_improvement,
  null => Icons.spa_outlined,
};

/// "Practice · 3 min · Gentle"
String wellnessMeta(WellnessItem i) =>
    [i.kind?.label, if (i.durationMinutes > 0) '${i.durationMinutes} min', i.difficulty?.label].whereType<String>().join(' · ');

class WellnessPill extends StatelessWidget {
  const WellnessPill({super.key, required this.label, required this.selected, required this.onTap, this.color = AppColors.chipSelected, this.icon});
  final String label;
  final bool selected;
  final VoidCallback onTap;
  final Color color;
  final IconData? icon;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      button: true,
      selected: selected,
      child: PressScale(
        onTap: onTap,
        radius: 22,
        tint: color,
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 260),
          curve: Motion.easeOut,
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 9),
          decoration: BoxDecoration(
            color: selected ? color : Colors.white,
            borderRadius: BorderRadius.circular(22),
            border: Border.all(color: selected ? color : AppColors.border),
          ),
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              if (icon != null) ...[Icon(icon, size: 16, color: selected ? Colors.white : color), const SizedBox(width: 7)],
              Text(
                label,
                style: TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: selected ? Colors.white : AppColors.textDark),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class FavouriteButton extends StatelessWidget {
  const FavouriteButton({super.key, required this.saved, required this.onTap, this.size = 22});
  final bool saved;
  final VoidCallback onTap;
  final double size;

  @override
  Widget build(BuildContext context) {
    return IconButton(
      tooltip: saved ? 'Remove from saved' : 'Save',
      onPressed: onTap,
      icon: AnimatedSwitcher(
        duration: const Duration(milliseconds: 420),
        reverseDuration: Duration.zero,
        switchInCurve: Curves.elasticOut,
        transitionBuilder: (child, a) => ScaleTransition(scale: a, child: child),
        child: Icon(
          saved ? Icons.favorite : Icons.favorite_border,
          key: ValueKey(saved),
          size: size,
          color: saved ? AppColors.sos : AppColors.textMuted,
        ),
      ),
    );
  }
}

/// Square cover: the signed image, or the category colour with the kind icon.
class WellnessCover extends StatelessWidget {
  const WellnessCover({super.key, required this.item, this.size = 64, this.radius = 16});
  final WellnessItem item;
  final double size;
  final double radius;

  @override
  Widget build(BuildContext context) {
    final color = wellnessColor(item.category);
    final fallback = Container(
      decoration: BoxDecoration(
        gradient: LinearGradient(begin: Alignment.topLeft, end: Alignment.bottomRight, colors: [Color.lerp(color, Colors.white, 0.35)!, color]),
      ),
      alignment: Alignment.center,
      child: FloatBob(distance: size * 0.06, child: Icon(wellnessIcon(item.kind), color: Colors.white, size: size * 0.42)),
    );
    return ClipRRect(
      borderRadius: BorderRadius.circular(radius),
      child: SizedBox(
        width: size,
        height: size,
        child: item.imageUrl == null
            ? fallback
            : CachedNetworkImage(
                imageUrl: item.imageUrl!,
                fit: BoxFit.cover,
                placeholder: (_, __) => const Shimmer(child: SkeletonBox(height: double.infinity, radius: 0)),
                errorWidget: (_, __, ___) => fallback,
              ),
      ),
    );
  }
}

class WellnessCard extends StatelessWidget {
  const WellnessCard({super.key, required this.item, required this.saved, required this.onTap, required this.onFavourite});
  final WellnessItem item;
  final bool saved;
  final VoidCallback onTap;
  final VoidCallback onFavourite;

  @override
  Widget build(BuildContext context) {
    final color = wellnessColor(item.category);
    return PressScale(
      tint: color,
      child: Material(
        color: Color.lerp(Colors.white, color, 0.07),
        borderRadius: BorderRadius.circular(20),
        child: InkWell(
          borderRadius: BorderRadius.circular(20),
          onTap: onTap,
          child: Padding(
            padding: const EdgeInsets.fromLTRB(14, 14, 4, 14),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                WellnessCover(item: item),
                const SizedBox(width: 14),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        (item.category?.label ?? '').toUpperCase(),
                        style: TextStyle(fontSize: 10, letterSpacing: 1, fontWeight: FontWeight.w700, color: color),
                      ),
                      const SizedBox(height: 3),
                      Text(
                        item.title,
                        style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15, color: AppColors.textDark),
                      ),
                      const SizedBox(height: 3),
                      Text(item.summary, maxLines: 2, overflow: TextOverflow.ellipsis, style: AppTextStyles.body(size: 12)),
                      const SizedBox(height: 6),
                      Row(
                        children: [
                          Flexible(
                            child: Text(wellnessMeta(item), style: AppTextStyles.body(size: 11, color: AppColors.textLabel)),
                          ),
                          if (item.hasAudio) ...[const SizedBox(width: 6), const Icon(Icons.headphones_outlined, size: 13, color: AppColors.textLabel)],
                        ],
                      ),
                    ],
                  ),
                ),
                FavouriteButton(saved: saved, onTap: onFavourite),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class WellnessListSkeleton extends StatelessWidget {
  const WellnessListSkeleton({super.key, this.count = 4});
  final int count;

  @override
  Widget build(BuildContext context) {
    return Shimmer(
      child: Column(
        children: [
          for (var i = 0; i < count; i++)
            Container(
              margin: const EdgeInsets.only(bottom: 12),
              padding: const EdgeInsets.all(14),
              decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(20)),
              child: const Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  SkeletonBox(width: 64, height: 64, radius: 16),
                  SizedBox(width: 14),
                  Expanded(child: SkeletonLines(lines: 3)),
                ],
              ),
            ),
        ],
      ),
    );
  }
}

class WellnessDetailSkeleton extends StatelessWidget {
  const WellnessDetailSkeleton({super.key});

  @override
  Widget build(BuildContext context) {
    return const Shimmer(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SkeletonBox(height: 180, radius: 22),
          SizedBox(height: 20),
          SkeletonBox(width: 120, height: 10),
          SizedBox(height: 12),
          SkeletonBox(width: 240, height: 26),
          SizedBox(height: 16),
          SkeletonLines(lines: 4),
          SizedBox(height: 24),
          SkeletonBox(height: 56, radius: 16),
          SizedBox(height: 10),
          SkeletonBox(height: 56, radius: 16),
        ],
      ),
    );
  }
}

/// Empty or error message with an optional action.
class WellnessMessage extends StatelessWidget {
  const WellnessMessage({super.key, required this.icon, required this.title, this.body, this.actionLabel, this.onAction});
  final IconData icon;
  final String title;
  final String? body;
  final String? actionLabel;
  final VoidCallback? onAction;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(22),
      decoration: BoxDecoration(color: AppColors.cardBackground, borderRadius: BorderRadius.circular(22)),
      child: Column(
        children: [
          Icon(icon, color: AppColors.textMuted, size: 28),
          const SizedBox(height: 10),
          Text(title, textAlign: TextAlign.center, style: AppTextStyles.heading(size: 20)),
          if (body != null) ...[const SizedBox(height: 6), Text(body!, textAlign: TextAlign.center, style: AppTextStyles.body(size: 13))],
          if (actionLabel != null) ...[
            const SizedBox(height: 14),
            OutlinedButton(
              onPressed: onAction,
              style: OutlinedButton.styleFrom(
                side: const BorderSide(color: AppColors.border),
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
              ),
              child: Text(actionLabel!, style: const TextStyle(color: AppColors.textDark)),
            ),
          ],
        ],
      ),
    );
  }
}

/// Error card: "Sign in" when the session ended, otherwise "Try again".
class WellnessError extends StatelessWidget {
  const WellnessError({super.key, required this.message, required this.sessionExpired, required this.onRetry});
  final String message;
  final bool sessionExpired;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    return WellnessMessage(
      icon: sessionExpired ? Icons.lock_outline : Icons.cloud_off_outlined,
      title: sessionExpired ? 'Please sign in again' : "Couldn't load this",
      body: message,
      actionLabel: sessionExpired ? 'Sign in' : 'Try again',
      onAction: sessionExpired ? () => Navigator.of(context).pushNamedAndRemoveUntil('/welcome', (_) => false) : onRetry,
    );
  }
}
