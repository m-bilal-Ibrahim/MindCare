import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import 'drift_band.dart';
import 'motion.dart';

/// Gradients for the page headers, all from the deep brown to the orange.
/// They stay dark enough on the left for the white text.
abstract final class BandColors {
  static const care = [Color(0xFF5B1A03), Color(0xFF9A3A08), Color(0xFFD0580F)];
  static const schedule = [Color(0xFF4A1502), Color(0xFF8F3208), Color(0xFFC96A12)];
  static const journal = [Color(0xFF3D1203), Color(0xFF7A2806), Color(0xFFC9500F)];
  static const plan = [Color(0xFF6B2404), Color(0xFFA8480A), Color(0xFFD07A1A)];
  static const progress = [Color(0xFF5B1A03), Color(0xFFA63E08), Color(0xFFD98A1E)];
  static const circles = [Color(0xFF4A1502), Color(0xFFA03A0C), Color(0xFFDB6A24)];
}

/// A page's title on a slowly shifting gradient, with icons floating beside
/// it (or [trailing] instead of them).
class PageBand extends StatelessWidget {
  const PageBand({super.key, required this.title, required this.subtitle, required this.colors, this.icons = const [], this.trailing});
  final String title;
  final String subtitle;
  final List<Color> colors;
  final List<IconData> icons;
  final Widget? trailing;

  @override
  Widget build(BuildContext context) => DriftBand(
        colors: colors,
        orbs: const [AppColors.moodContent, AppColors.accent, AppColors.amber],
        padding: const EdgeInsets.fromLTRB(20, 22, 16, 22),
        child: Row(
          children: [
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(title, style: AppTextStyles.heading(size: 26).copyWith(color: Colors.white)),
                  const SizedBox(height: 6),
                  Text(subtitle, style: AppTextStyles.body(size: 14, color: Colors.white.withValues(alpha: 0.9))),
                ],
              ),
            ),
            const SizedBox(width: 12),
            trailing ?? _floating(),
          ],
        ),
      );

  Widget _floating() => ExcludeSemantics(
        child: SizedBox(
          width: 84,
          height: 44 + (icons.length - 1) * 30,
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
      );
}
