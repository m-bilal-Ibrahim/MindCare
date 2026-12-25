import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../models/community_data.dart';
import '../common/skeleton.dart';
import '../motion/motion.dart';

/// Gradient tile for one of my circles (horizontal strip).
class CircleTagCard extends StatelessWidget {
  const CircleTagCard({super.key, required this.circle, this.onTap});
  final Circle circle;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    return PressScale(
      onTap: onTap,
      wash: false,
      tint: circle.topic.gradient.last,
      child: SizedBox(
        width: 110,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Container(
              height: 110,
              width: double.infinity,
              padding: const EdgeInsets.all(10),
              alignment: Alignment.bottomLeft,
              decoration: BoxDecoration(
                borderRadius: BorderRadius.circular(20),
                gradient: LinearGradient(colors: circle.topic.gradient, begin: Alignment.topLeft, end: Alignment.bottomRight),
              ),
              child: Text(
                circle.topic.label,
                style: const TextStyle(color: Colors.white, fontSize: 11, fontWeight: FontWeight.w700),
              ),
            ),
            const SizedBox(height: 8),
            Text(
              circle.name,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14),
            ),
            Text(_members(circle.memberCount), style: const TextStyle(fontSize: 12, color: AppColors.textMuted)),
          ],
        ),
      ),
    );
  }
}

String _members(int n) => n == 1 ? '1 member' : '$n members';

/// A row in discover: tile, name, topic, members, joined tick.
class CircleRow extends StatelessWidget {
  const CircleRow({super.key, required this.circle, required this.onTap});
  final Circle circle;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: PressScale(
        child: Material(
          color: Colors.white,
          borderRadius: BorderRadius.circular(20),
          child: InkWell(
            borderRadius: BorderRadius.circular(20),
            onTap: onTap,
            child: Padding(
              padding: const EdgeInsets.all(14),
              child: Row(
                children: [
                  Container(
                    width: 52,
                    height: 52,
                    decoration: BoxDecoration(
                      borderRadius: BorderRadius.circular(16),
                      gradient: LinearGradient(colors: circle.topic.gradient, begin: Alignment.topLeft, end: Alignment.bottomRight),
                    ),
                  ),
                  const SizedBox(width: 14),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          circle.name,
                          style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15, color: AppColors.textDark),
                        ),
                        const SizedBox(height: 2),
                        Text(circle.description, maxLines: 2, overflow: TextOverflow.ellipsis, style: AppTextStyles.body(size: 12)),
                        const SizedBox(height: 4),
                        Text('${circle.topic.label} · ${_members(circle.memberCount)}', style: AppTextStyles.body(size: 11, color: AppColors.textLabel)),
                      ],
                    ),
                  ),
                  if (circle.isMember) const Icon(Icons.check_circle, size: 18, color: AppColors.chipSelected),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class CircleRowsSkeleton extends StatelessWidget {
  const CircleRowsSkeleton({super.key, this.count = 3});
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
                children: [
                  SkeletonBox(width: 52, height: 52, radius: 16),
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

class PostsSkeleton extends StatelessWidget {
  const PostsSkeleton({super.key, this.count = 2});
  final int count;

  @override
  Widget build(BuildContext context) {
    return Shimmer(
      child: Column(
        children: [
          for (var i = 0; i < count; i++)
            Container(
              margin: const EdgeInsets.only(bottom: 14),
              padding: const EdgeInsets.all(18),
              decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(20)),
              child: const Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      SkeletonBox(height: 36, circle: true),
                      SizedBox(width: 10),
                      Expanded(child: SkeletonLines(lines: 2, lastWidthFactor: 0.4)),
                    ],
                  ),
                  SizedBox(height: 14),
                  SkeletonLines(lines: 3),
                ],
              ),
            ),
        ],
      ),
    );
  }
}

/// Community ban from me/.ban: the backend's own message.
class BanBanner extends StatelessWidget {
  const BanBanner({super.key, required this.ban});
  final CommunityBan ban;

  @override
  Widget build(BuildContext context) {
    return Container(
      margin: const EdgeInsets.only(bottom: 16),
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(color: AppColors.insightBoltBg, borderRadius: BorderRadius.circular(16)),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Icon(Icons.pause_circle_outline, size: 20, color: AppColors.sos),
          const SizedBox(width: 10),
          Expanded(
            child: Text(ban.message, style: AppTextStyles.body(size: 13, color: AppColors.textDark)),
          ),
        ],
      ),
    );
  }
}
