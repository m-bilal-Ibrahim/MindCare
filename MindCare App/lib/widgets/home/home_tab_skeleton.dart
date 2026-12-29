import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';
import '../common/page_skeletons.dart';
import '../common/skeleton.dart';

/// Placeholder for a main tab while the account loads, in the shape of that
/// tab: 0 Home, 1 Care, 2 Pulse, 4 Me. (Circles has skeletons of its own.)
class HomeTabSkeleton extends StatelessWidget {
  const HomeTabSkeleton({super.key, required this.tab});
  final int tab;

  @override
  Widget build(BuildContext context) {
    return ColoredBox(
      color: AppColors.background,
      child: SafeArea(
        bottom: false,
        child: SingleChildScrollView(
          physics: const NeverScrollableScrollPhysics(),
          padding: const EdgeInsets.fromLTRB(24, 16, 24, 24),
          child: tab == 1
              ? const TherapistListSkeleton(withSearch: true)
              : Shimmer(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: switch (tab) {
                      0 => _home,
                      2 => _pulse,
                      _ => _me,
                    },
                  ),
                ),
        ),
      ),
    );
  }

  static const _gap = SizedBox(height: 20);
  static const _caption = SkeletonBox(width: 130, height: 11);

  static Widget _row(List<Widget> cells) => Row(
    children: [
      for (final (i, c) in cells.indexed) ...[if (i > 0) const SizedBox(width: 12), Expanded(child: c)],
    ],
  );

  List<Widget> get _home => [
    const Row(
      children: [
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [_caption, SizedBox(height: 12), SkeletonBox(width: 190, height: 26), SizedBox(height: 8), SkeletonBox(width: 110, height: 26)],
          ),
        ),
        SkeletonBox(height: 42, circle: true),
        SizedBox(width: 8),
        SkeletonBox(height: 42, circle: true),
        SizedBox(width: 8),
        SkeletonBox(height: 44, circle: true),
      ],
    ),
    _gap,
    const SkeletonBox(height: 200, radius: 24),
    const SizedBox(height: 16),
    _row(const [
      SkeletonBox(height: 226, radius: 20),
      Column(children: [SkeletonBox(height: 107, radius: 20), SizedBox(height: 12), SkeletonBox(height: 107, radius: 20)]),
    ]),
    _gap,
    _caption,
    const SizedBox(height: 12),
    const SkeletonBox(height: 106, radius: 20),
    _gap,
    _caption,
    const SizedBox(height: 12),
    _row(const [SkeletonBox(height: 92, radius: 18), SkeletonBox(height: 92, radius: 18), SkeletonBox(height: 92, radius: 18)]),
  ];

  List<Widget> get _pulse => [
    const SkeletonBox(height: 50, radius: 16),
    const SizedBox(height: 12),
    _caption,
    const SizedBox(height: 12),
    const SkeletonBox(width: 260, height: 26),
    const SizedBox(height: 18),
    const SkeletonCard(
      radius: 24,
      padding: 26,
      gap: 18,
      child: Column(children: [_caption, SizedBox(height: 28), SkeletonBox(height: 200, circle: true), SizedBox(height: 32), SkeletonLines(lines: 3, center: true)]),
    ),
    _row(const [SkeletonBox(height: 130, radius: 20), SkeletonBox(height: 130, radius: 20)]),
    const SizedBox(height: 12),
    const SkeletonBox(height: 130, radius: 20),
  ];

  List<Widget> get _me => [
    const Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [SkeletonBox(width: 40, height: 11), SkeletonBox(height: 42, circle: true)]),
    const SizedBox(height: 12),
    const SkeletonBox(height: 116, radius: 24),
    const SizedBox(height: 14),
    _row(const [SkeletonBox(height: 98, radius: 18), SkeletonBox(height: 98, radius: 18), SkeletonBox(height: 98, radius: 18)]),
    const SizedBox(height: 22),
    for (var i = 0; i < 2; i++) ...[
      _caption,
      const SizedBox(height: 12),
      const SkeletonBox(height: 192, radius: 20),
      const SizedBox(height: 22),
    ],
  ];
}
