import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/theme/app_colors.dart';
import '../../core/utils/app_feedback.dart';
import '../../models/program_data.dart';
import '../../providers/program_provider.dart';

/// Playback from this screen is not available yet, so nothing advances.
class AudioPlayerScreen extends StatelessWidget {
  const AudioPlayerScreen({super.key, required this.track});
  final AudioTrack track;

  static const _barHeights = [
    10,
    18,
    26,
    14,
    22,
    30,
    18,
    12,
    24,
    16,
    28,
    10,
    20,
    15,
    26,
    18,
    9,
    22,
    14,
    19,
    27,
    13,
    21,
    16,
  ];

  @override
  Widget build(BuildContext context) {
    final program = context.watch<ProgramProvider>();
    final bookmarked = program.isTrackBookmarked(track.id);

    return Scaffold(
      body: Container(
        decoration: const BoxDecoration(
          gradient: LinearGradient(
            colors: [AppColors.audioCardStart, Color(0xFF381003)],
            begin: Alignment.topCenter,
            end: Alignment.bottomCenter,
          ),
        ),
        child: SafeArea(
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 24),
            child: Column(
              children: [
                Row(
                  children: [
                    IconButton(
                      onPressed: () => Navigator.of(context).maybePop(),
                      icon: const Icon(Icons.expand_more, color: Colors.white),
                    ),
                    const Spacer(),
                    IconButton(
                      onPressed: () => context
                          .read<ProgramProvider>()
                          .toggleTrackBookmark(track.id),
                      icon: Icon(
                        bookmarked ? Icons.bookmark : Icons.bookmark_border,
                        color: Colors.white,
                      ),
                    ),
                  ],
                ),
                const Spacer(),
                if (track.tag.isNotEmpty) ...[
                  Text(
                    track.tag,
                    style: const TextStyle(
                      color: Colors.white54,
                      letterSpacing: 1,
                      fontSize: 11,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                  const SizedBox(height: 10),
                ],
                Text(
                  track.title,
                  textAlign: TextAlign.center,
                  style: const TextStyle(
                    color: Colors.white,
                    fontSize: 30,
                    fontFamily: 'serif',
                  ),
                ),
                const SizedBox(height: 20),
                if (track.arabic != null) ...[
                  Text(
                    track.arabic!,
                    textDirection: TextDirection.rtl,
                    textAlign: TextAlign.center,
                    style: const TextStyle(
                      color: Colors.white,
                      fontSize: 24,
                      height: 1.6,
                    ),
                  ),
                  const SizedBox(height: 14),
                ],
                if (track.translation.isNotEmpty)
                  Text(
                    track.translation,
                    textAlign: TextAlign.center,
                    style: const TextStyle(
                      color: Colors.white60,
                      fontSize: 15,
                      fontStyle: FontStyle.italic,
                    ),
                  ),
                const Spacer(),
                SizedBox(
                  height: 44,
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.center,
                    children: List.generate(_barHeights.length, (i) {
                      return Expanded(
                        child: Container(
                          margin: const EdgeInsets.symmetric(horizontal: 1.5),
                          height: _barHeights[i].toDouble(),
                          decoration: BoxDecoration(
                            color: Colors.white.withValues(alpha: 0.25),
                            borderRadius: BorderRadius.circular(2),
                          ),
                        ),
                      );
                    }),
                  ),
                ),
                const SizedBox(height: 10),
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    const Text(
                      'Playback not available yet',
                      style: TextStyle(
                        color: Colors.white54,
                        fontSize: 12,
                      ),
                    ),
                    Text(
                      track.duration,
                      style: const TextStyle(
                        color: Colors.white54,
                        fontSize: 12,
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 30),
                GestureDetector(
                  onTap: () => showMessage(context, 'Audio playback is not available yet.'),
                  child: Container(
                    width: 72,
                    height: 72,
                    decoration: const BoxDecoration(
                      color: Colors.white,
                      shape: BoxShape.circle,
                    ),
                    child: const Icon(
                      Icons.play_arrow,
                      color: AppColors.audioCardEnd,
                      size: 32,
                    ),
                  ),
                ),
                const SizedBox(height: 40),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
