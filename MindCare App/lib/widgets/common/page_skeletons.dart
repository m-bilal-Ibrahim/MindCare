import 'dart:async';

import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import 'skeleton.dart';

/// Skeletons in the shape of the page they stand in for. Each one brings its
/// own [Shimmer].

/// A white card with placeholder shapes inside, like the real cards.
class SkeletonCard extends StatelessWidget {
  const SkeletonCard({super.key, required this.child, this.radius = 20, this.padding = 16, this.gap = 12});
  final Widget child;
  final double radius;
  final double padding;
  final double gap;

  @override
  Widget build(BuildContext context) => Container(
    width: double.infinity,
    margin: EdgeInsets.only(bottom: gap),
    padding: EdgeInsets.all(padding),
    decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(radius)),
    child: child,
  );
}

/// Cards in a list: an icon or picture, then a title and a line below it.
class ListSkeleton extends StatelessWidget {
  const ListSkeleton({super.key, this.count = 4, this.leading = 40, this.circle = false, this.heading = false});
  final int count;

  /// Size of the icon or picture; 0 for none.
  final double leading;
  final bool circle;

  /// Starts with the page's title and intro line.
  final bool heading;

  @override
  Widget build(BuildContext context) => Shimmer(
    child: Column(
      mainAxisSize: MainAxisSize.min,
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        if (heading) ...const [SkeletonBox(width: 220, height: 26), SizedBox(height: 12), SkeletonBox(width: 150, height: 12), SizedBox(height: 24)],
        for (var i = 0; i < count; i++)
          SkeletonCard(
            child: Row(
              children: [
                if (leading > 0) ...[SkeletonBox(width: leading, height: leading, radius: 12, circle: circle), const SizedBox(width: 14)],
                Expanded(child: _titleAndLine(i)),
              ],
            ),
          ),
      ],
    ),
  );
}

/// Different lengths from row to row, so it reads as text and not as bars.
Widget _titleAndLine(int i) => Column(
  crossAxisAlignment: CrossAxisAlignment.start,
  children: [
    FractionallySizedBox(widthFactor: const [0.62, 0.48, 0.7][i % 3], child: const SkeletonBox(height: 14, radius: 7)),
    const SizedBox(height: 9),
    FractionallySizedBox(widthFactor: const [0.85, 0.72, 0.55][i % 3], child: const SkeletonBox(height: 10, radius: 5)),
  ],
);

/// Psychologist cards: photo, name, specialty, fee and the button row.
class TherapistListSkeleton extends StatelessWidget {
  const TherapistListSkeleton({super.key, this.count = 3, this.withSearch = false});
  final int count;

  /// Also the title, search box and filter chips of the Care tab.
  final bool withSearch;

  @override
  Widget build(BuildContext context) => Shimmer(
    child: Column(
      mainAxisSize: MainAxisSize.min,
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        if (withSearch) ...[
          const SkeletonBox(width: 50, height: 11),
          const SizedBox(height: 12),
          const SkeletonBox(width: 230, height: 28),
          const SizedBox(height: 22),
          const SkeletonCard(radius: 18, padding: 18, gap: 14, child: SkeletonBox(height: 14, radius: 7)),
          const Row(
            children: [
              Expanded(child: SkeletonBox(height: 38, radius: 19)),
              SizedBox(width: 8),
              Expanded(flex: 2, child: SkeletonBox(height: 38, radius: 19)),
              SizedBox(width: 8),
              Expanded(flex: 2, child: SkeletonBox(height: 38, radius: 19)),
            ],
          ),
          const SizedBox(height: 18),
        ],
        for (var i = 0; i < count; i++)
          SkeletonCard(
            padding: 18,
            gap: 14,
            child: Column(
              children: [
                Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const SkeletonBox(height: 52, circle: true),
                    const SizedBox(width: 14),
                    Expanded(child: Padding(padding: const EdgeInsets.only(top: 6), child: _titleAndLine(i))),
                    const SizedBox(width: 14),
                    const SkeletonBox(width: 54, height: 14, radius: 7),
                  ],
                ),
                const SizedBox(height: 18),
                const Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [SkeletonBox(width: 70, height: 24, radius: 12), SkeletonBox(width: 96, height: 38, radius: 14)],
                ),
              ],
            ),
          ),
      ],
    ),
  );
}

/// One psychologist: photo and name in the middle, then text and chips.
class TherapistDetailSkeleton extends StatelessWidget {
  const TherapistDetailSkeleton({super.key});

  @override
  Widget build(BuildContext context) => const Shimmer(
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Center(
          child: Column(
            children: [
              SkeletonBox(height: 84, circle: true),
              SizedBox(height: 16),
              SkeletonBox(width: 180, height: 22),
              SizedBox(height: 10),
              SkeletonBox(width: 230, height: 11),
              SizedBox(height: 8),
              SkeletonBox(width: 120, height: 11),
            ],
          ),
        ),
        SizedBox(height: 32),
        SkeletonBox(width: 60, height: 11),
        SizedBox(height: 12),
        SkeletonLines(lines: 4),
        SizedBox(height: 26),
        SkeletonBox(width: 90, height: 11),
        SizedBox(height: 12),
        Row(children: [SkeletonBox(width: 90, height: 34, radius: 17), SizedBox(width: 8), SkeletonBox(width: 110, height: 34, radius: 17)]),
        SizedBox(height: 32),
        SkeletonBox(height: 54, radius: 18),
      ],
    ),
  );
}

/// Booking: who it is with, the day strip and the free times.
class ScheduleSkeleton extends StatelessWidget {
  const ScheduleSkeleton({super.key});

  @override
  Widget build(BuildContext context) {
    Widget row(int count, double height, double radius) => Row(
      children: [
        for (var i = 0; i < count; i++) ...[if (i > 0) const SizedBox(width: 10), Expanded(child: SkeletonBox(height: height, radius: radius))],
      ],
    );
    return Shimmer(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(children: [const SkeletonBox(height: 48, circle: true), const SizedBox(width: 14), Expanded(child: _titleAndLine(0))]),
          const SizedBox(height: 26),
          row(5, 74, 18),
          const SizedBox(height: 26),
          const SkeletonBox(width: 100, height: 11),
          const SizedBox(height: 14),
          for (var i = 0; i < 3; i++) Padding(padding: const EdgeInsets.only(bottom: 10), child: row(2, 52, 16)),
        ],
      ),
    );
  }
}

/// Level card, the numbers under it and the badge grid.
class RewardsSkeleton extends StatelessWidget {
  const RewardsSkeleton({super.key});

  @override
  Widget build(BuildContext context) => Shimmer(
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const SkeletonCard(
          radius: 24,
          padding: 20,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [SkeletonBox(width: 80, height: 11), SizedBox(height: 14), SkeletonBox(width: 160, height: 26), SizedBox(height: 18), SkeletonBox(height: 8, radius: 4)],
          ),
        ),
        SkeletonCard(
          child: Row(
            children: [
              for (var i = 0; i < 4; i++)
                const Expanded(
                  child: Column(children: [SkeletonBox(width: 34, height: 20), SizedBox(height: 8), SkeletonBox(width: 48, height: 9)]),
                ),
            ],
          ),
        ),
        const SizedBox(height: 10),
        const SkeletonBox(width: 110, height: 11),
        const SizedBox(height: 14),
        for (var r = 0; r < 2; r++)
          Padding(
            padding: const EdgeInsets.only(bottom: 12),
            child: Row(
              children: [
                for (var i = 0; i < 3; i++) ...[if (i > 0) const SizedBox(width: 12), const Expanded(child: SkeletonBox(height: 104, radius: 18))],
              ],
            ),
          ),
      ],
    ),
  );
}

/// A switch per row, in one card.
class SwitchListSkeleton extends StatelessWidget {
  const SwitchListSkeleton({super.key});

  @override
  Widget build(BuildContext context) => Shimmer(
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const SkeletonBox(width: 220, height: 26),
        const SizedBox(height: 14),
        const SkeletonBox(width: 260, height: 12),
        const SizedBox(height: 24),
        SkeletonCard(
          child: Column(
            children: [
              for (var i = 0; i < 5; i++)
                Padding(
                  padding: const EdgeInsets.symmetric(vertical: 12),
                  child: Row(children: [Expanded(child: _titleAndLine(i)), const SizedBox(width: 20), const SkeletonBox(width: 46, height: 26, radius: 13)]),
                ),
            ],
          ),
        ),
      ],
    ),
  );
}

/// A conversation: bubbles from both sides, newest at the bottom.
class ConversationSkeleton extends StatelessWidget {
  const ConversationSkeleton({super.key});

  @override
  Widget build(BuildContext context) => Shimmer(
    child: ListView(
      reverse: true,
      physics: const NeverScrollableScrollPhysics(),
      padding: const EdgeInsets.all(16),
      children: [
        for (final (mine, width, height) in const [(true, 190.0, 44.0), (false, 240.0, 62.0), (false, 150.0, 44.0), (true, 230.0, 62.0), (false, 200.0, 44.0)])
          Padding(
            padding: const EdgeInsets.only(bottom: 10),
            child: Align(alignment: mine ? Alignment.centerRight : Alignment.centerLeft, child: SkeletonBox(width: width, height: height, radius: 16)),
          ),
      ],
    ),
  );
}

/// The server can take a minute to wake up; says so after six seconds.
class SlowServerNote extends StatefulWidget {
  const SlowServerNote({super.key});

  @override
  State<SlowServerNote> createState() => _SlowServerNoteState();
}

class _SlowServerNoteState extends State<SlowServerNote> {
  bool _slow = false;
  late final Timer _timer = Timer(const Duration(seconds: 6), () => setState(() => _slow = true));

  @override
  void initState() {
    super.initState();
    _timer;
  }

  @override
  void dispose() {
    _timer.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => !_slow
      ? const SizedBox.shrink()
      : Padding(
          padding: const EdgeInsets.only(top: 12),
          child: Text(
            'Waking up the MindCare server. This can take up to a minute.',
            textAlign: TextAlign.center,
            style: AppTextStyles.body(size: 13, color: AppColors.textDark),
          ),
        );
}
