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
  const ListSkeleton({super.key, this.count = 4, this.leading = 40, this.circle = false, this.heading = false, this.trailing, this.lines = 1, this.gap = 12, this.radius = 20});
  final int count;

  /// Size of the icon or picture; 0 for none.
  final double leading;
  final bool circle;

  /// Starts with the page's title and intro line.
  final bool heading;

  /// What sits at the right end of a row: a time, a button, an icon.
  final Widget? trailing;

  /// Lines under the title.
  final int lines;
  final double gap;
  final double radius;

  @override
  Widget build(BuildContext context) => Shimmer(
    child: Column(
      mainAxisSize: MainAxisSize.min,
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        if (heading) ...const [SkeletonBox(width: 220, height: 26), SizedBox(height: 12), SkeletonBox(width: 150, height: 12), SizedBox(height: 24)],
        for (var i = 0; i < count; i++)
          SkeletonCard(
            gap: gap,
            radius: radius,
            child: Row(
              children: [
                if (leading > 0) ...[SkeletonBox(width: leading, height: leading, radius: 12, circle: circle), const SizedBox(width: 14)],
                Expanded(child: _titleAndLine(i, lines: lines)),
                if (trailing != null) ...[const SizedBox(width: 12), trailing!],
              ],
            ),
          ),
      ],
    ),
  );
}

/// Different lengths from row to row, so it reads as text and not as bars.
Widget _titleAndLine(int i, {int lines = 1}) => Column(
  crossAxisAlignment: CrossAxisAlignment.start,
  children: [
    FractionallySizedBox(widthFactor: const [0.62, 0.48, 0.7][i % 3], child: const SkeletonBox(height: 14, radius: 7)),
    for (var l = 0; l < lines; l++) ...[
      SizedBox(height: l == 0 ? 9 : 7),
      FractionallySizedBox(widthFactor: const [0.85, 0.72, 0.55][(i + l) % 3], child: const SkeletonBox(height: 10, radius: 5)),
    ],
  ],
);

const _caption = SkeletonBox(width: 110, height: 11);

/// The coloured header ([PageBand]): title, line, and what floats on the right.
class BandSkeleton extends StatelessWidget {
  const BandSkeleton({super.key, this.photo = false});

  /// One round photo instead of the floating icons.
  final bool photo;

  @override
  Widget build(BuildContext context) => SkeletonCard(
    radius: 24,
    padding: 20,
    gap: 0,
    child: SizedBox(
      height: 96,
      child: Row(
        children: [
          const Expanded(
            child: Column(
              mainAxisAlignment: MainAxisAlignment.center,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                FractionallySizedBox(widthFactor: 0.9, child: SkeletonBox(height: 24)),
                SizedBox(height: 12),
                FractionallySizedBox(widthFactor: 0.75, child: SkeletonBox(height: 12, radius: 6)),
              ],
            ),
          ),
          const SizedBox(width: 12),
          if (photo)
            const SkeletonBox(height: 72, circle: true)
          else
            const SizedBox(
              width: 80,
              child: Stack(
                children: [
                  Positioned(left: 0, top: 0, child: SkeletonBox(height: 42, circle: true)),
                  Positioned(left: 38, top: 27, child: SkeletonBox(height: 42, circle: true)),
                  Positioned(left: 0, top: 54, child: SkeletonBox(height: 42, circle: true)),
                ],
              ),
            ),
        ],
      ),
    ),
  );
}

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
          const Row(
            children: [SkeletonBox(width: 50, height: 11), Spacer(), SkeletonBox(height: 42, circle: true), SizedBox(width: 10), SkeletonBox(height: 42, circle: true)],
          ),
          const SizedBox(height: 14),
          const BandSkeleton(),
          const SizedBox(height: 16),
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
                    Expanded(child: _titleAndLine(i, lines: 3)),
                    const SizedBox(width: 14),
                    const Column(
                      crossAxisAlignment: CrossAxisAlignment.end,
                      children: [SkeletonBox(width: 58, height: 14, radius: 7), SizedBox(height: 8), SkeletonBox(width: 44, height: 9)],
                    ),
                  ],
                ),
                const SizedBox(height: 18),
                const Row(
                  children: [Expanded(child: Align(alignment: Alignment.centerLeft, child: SkeletonBox(width: 70, height: 24, radius: 12))), SkeletonBox(width: 18, height: 22, radius: 4), SizedBox(width: 14), SkeletonBox(width: 96, height: 38, radius: 14)],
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
              SizedBox(height: 33),
              SkeletonBox(height: 84, circle: true),
              SizedBox(height: 33),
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
        SizedBox(height: 26),
        SkeletonBox(width: 90, height: 11),
        SizedBox(height: 12),
        SkeletonBox(width: 130, height: 12, radius: 6),
        SizedBox(height: 32),
        SkeletonBox(height: 54, radius: 18),
      ],
    ),
  );
}

/// Booking: whose week it is, the next session, the day strip and the free
/// times. [reschedule] has a heading instead of the first two.
class ScheduleSkeleton extends StatelessWidget {
  const ScheduleSkeleton({super.key, this.reschedule = false});
  final bool reschedule;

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
          if (reschedule) ...const [
            SkeletonBox(width: 200, height: 12, radius: 6),
            SizedBox(height: 12),
            SkeletonBox(width: 240, height: 22),
            SizedBox(height: 14),
            SkeletonLines(lines: 2),
            SizedBox(height: 20),
          ] else ...[
            const BandSkeleton(photo: true),
            const SizedBox(height: 22),
            const Align(alignment: Alignment.centerRight, child: SkeletonBox(width: 90, height: 12, radius: 6)),
            const SizedBox(height: 20),
            SkeletonCard(
              padding: 18,
              gap: 22,
              child: Row(children: [const SkeletonBox(width: 24, height: 24, radius: 6), const SizedBox(width: 12), Expanded(child: _titleAndLine(0))]),
            ),
            _caption,
            const SizedBox(height: 12),
          ],
          row(5, 74, 18),
          const SizedBox(height: 20),
          _caption,
          const SizedBox(height: 12),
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
        const Row(
          children: [
            Expanded(
              flex: 4,
              child: SkeletonCard(
                child: SizedBox(
                  height: 100,
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [SkeletonBox(height: 32, circle: true), SizedBox(height: 14), SkeletonBox(width: 70, height: 20), SizedBox(height: 10), SkeletonBox(width: 54, height: 10)],
                  ),
                ),
              ),
            ),
            SizedBox(width: 12),
            Expanded(
              flex: 6,
              child: SkeletonCard(
                child: SizedBox(
                  height: 100,
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      SkeletonBox(width: 50, height: 11),
                      SizedBox(height: 24),
                      Row(
                        children: [
                          Expanded(child: Align(alignment: Alignment.centerLeft, child: SkeletonBox(width: 30, height: 36))),
                          Expanded(child: Align(alignment: Alignment.centerLeft, child: SkeletonBox(width: 30, height: 36))),
                          Expanded(child: Align(alignment: Alignment.centerLeft, child: SkeletonBox(width: 30, height: 36))),
                        ],
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ],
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

/// Notification settings: header, the main switch, then a card per switch.
class SwitchListSkeleton extends StatelessWidget {
  const SwitchListSkeleton({super.key});

  @override
  Widget build(BuildContext context) => Shimmer(
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const BandSkeleton(),
        const SizedBox(height: 20),
        for (var i = 0; i < 5; i++) ...[
          SkeletonCard(
            padding: 14,
            gap: 10,
            child: Row(
              children: [
                const SkeletonBox(height: 42, circle: true),
                const SizedBox(width: 14),
                Expanded(child: _titleAndLine(i)),
                const SizedBox(width: 14),
                const SkeletonBox(width: 48, height: 28, radius: 14),
              ],
            ),
          ),
          if (i == 0) ...const [SizedBox(height: 14), _caption, SizedBox(height: 12)],
        ],
      ],
    ),
  );
}

/// A conversation: bubbles from both sides, newest at the bottom. With
/// [inList] it goes inside a page that scrolls, oldest at the top.
class ConversationSkeleton extends StatelessWidget {
  const ConversationSkeleton({super.key, this.inList = false});
  final bool inList;

  @override
  Widget build(BuildContext context) => Shimmer(
    child: ListView(
      reverse: !inList,
      shrinkWrap: inList,
      physics: const NeverScrollableScrollPhysics(),
      padding: inList ? EdgeInsets.zero : const EdgeInsets.all(16),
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

/// Notifications: the day, then rows with an icon, two lines and the time.
class NotificationsSkeleton extends StatelessWidget {
  const NotificationsSkeleton({super.key});

  @override
  Widget build(BuildContext context) => const Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      Padding(padding: EdgeInsets.only(left: 4, bottom: 12), child: Shimmer(child: SkeletonBox(width: 50, height: 10))),
      ListSkeleton(count: 5, lines: 2, gap: 10, radius: 18, trailing: SkeletonBox(width: 26, height: 10, radius: 5)),
    ],
  );
}

/// Past sessions: header, then who and when, the summary and the notes line.
class PastSessionsSkeleton extends StatelessWidget {
  const PastSessionsSkeleton({super.key});

  @override
  Widget build(BuildContext context) => Shimmer(
    child: Column(
      children: [
        const BandSkeleton(),
        const SizedBox(height: 20),
        for (var i = 0; i < 3; i++)
          SkeletonCard(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(children: [const SkeletonBox(width: 38, height: 38, radius: 11), const SizedBox(width: 12), Expanded(child: _titleAndLine(i))]),
                const SizedBox(height: 14),
                const SkeletonLines(lines: 2, lineHeight: 11),
                const SizedBox(height: 14),
                const SkeletonBox(width: 170, height: 9),
              ],
            ),
          ),
      ],
    ),
  );
}

/// Journal entries: the mood's dot, the date, the title and two lines.
class JournalEntriesSkeleton extends StatelessWidget {
  const JournalEntriesSkeleton({super.key});

  @override
  Widget build(BuildContext context) => Shimmer(
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [_caption, SkeletonBox(width: 130, height: 10, radius: 5)]),
        const SizedBox(height: 12),
        for (var i = 0; i < 3; i++)
          SkeletonCard(
            radius: 18,
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const SkeletonBox(height: 12, circle: true),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [const SkeletonBox(width: 120, height: 10, radius: 5), const SizedBox(height: 12), _titleAndLine(i, lines: 2)],
                  ),
                ),
              ],
            ),
          ),
      ],
    ),
  );
}

/// Emergency contacts: the intro, a card each and the button.
class ContactsSkeleton extends StatelessWidget {
  const ContactsSkeleton({super.key});

  @override
  Widget build(BuildContext context) => const Column(
    children: [
      Shimmer(child: SkeletonLines(lines: 2)),
      SizedBox(height: 20),
      ListSkeleton(count: 2, leading: 0, gap: 8, radius: 12, trailing: SkeletonBox(width: 20, height: 22, radius: 5)),
      SizedBox(height: 12),
      Shimmer(child: SkeletonBox(height: 58, radius: 18)),
    ],
  );
}

/// The session a reminder opens: the round picture, the name and Join.
class SessionSkeleton extends StatelessWidget {
  const SessionSkeleton({super.key});

  @override
  Widget build(BuildContext context) => const Padding(
    padding: EdgeInsets.only(top: 120),
    child: Shimmer(
      child: Column(
        children: [
          SkeletonBox(height: 130, circle: true),
          SizedBox(height: 34),
          SkeletonBox(width: 190, height: 26),
          SizedBox(height: 14),
          SkeletonBox(width: 230, height: 12, radius: 6),
          SizedBox(height: 26),
          SkeletonBox(width: 150, height: 46, radius: 16),
        ],
      ),
    ),
  );
}

/// Your progress: header, streak and average, the mood chart and a pattern.
class ProgressSkeleton extends StatelessWidget {
  const ProgressSkeleton({super.key});

  @override
  Widget build(BuildContext context) => const Shimmer(
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        BandSkeleton(),
        SizedBox(height: 20),
        Row(
          children: [
            Expanded(flex: 6, child: SkeletonBox(height: 112, radius: 20)),
            SizedBox(width: 12),
            Expanded(flex: 5, child: SkeletonBox(height: 112, radius: 20)),
          ],
        ),
        SizedBox(height: 22),
        Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [_caption, SkeletonBox(width: 130, height: 32, radius: 14)]),
        SizedBox(height: 12),
        SkeletonBox(height: 180, radius: 20),
        SizedBox(height: 22),
        _caption,
        SizedBox(height: 12),
        SkeletonBox(height: 72, radius: 18),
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
