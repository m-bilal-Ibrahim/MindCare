import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../models/wellness_data.dart';
import '../common/skeleton.dart';
import '../motion/motion.dart';

Color wellnessColor(WellnessCategory? c) => switch (c) {
  WellnessCategory.stressReduction || WellnessCategory.relaxation => AppColors.programBreath,
  WellnessCategory.exercise || WellnessCategory.yoga => AppColors.programBody,
  WellnessCategory.mindfulness => AppColors.programThinking,
  WellnessCategory.sleep => AppColors.infoBoxText,
  WellnessCategory.nutrition => AppColors.amberSegment,
  null => AppColors.textMuted,
};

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
  const WellnessPill({super.key, required this.label, required this.selected, required this.onTap});
  final String label;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      button: true,
      selected: selected,
      child: GestureDetector(
        onTap: onTap,
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 150),
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 9),
          decoration: BoxDecoration(
            color: selected ? AppColors.chipSelected : Colors.white,
            borderRadius: BorderRadius.circular(22),
            border: Border.all(color: selected ? AppColors.chipSelected : AppColors.border),
          ),
          child: Text(
            label,
            style: TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: selected ? Colors.white : AppColors.textDark),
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
      icon: Icon(saved ? Icons.favorite : Icons.favorite_border, size: size, color: saved ? AppColors.sos : AppColors.textMuted),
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
      color: color.withValues(alpha: 0.16),
      alignment: Alignment.center,
      child: Icon(wellnessIcon(item.kind), color: color, size: size * 0.4),
    );
    return ClipRRect(
      borderRadius: BorderRadius.circular(radius),
      child: SizedBox(
        width: size,
        height: size,
        child: item.imageUrl == null ? fallback : Image.network(item.imageUrl!, fit: BoxFit.cover, errorBuilder: (_, __, ___) => fallback),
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
    return PressScale(
      child: Material(
        color: Colors.white,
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
                        style: TextStyle(fontSize: 10, letterSpacing: 1, fontWeight: FontWeight.w700, color: wellnessColor(item.category)),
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
