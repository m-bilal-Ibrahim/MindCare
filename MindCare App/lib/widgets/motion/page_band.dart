import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import 'drift_band.dart';
import 'motion.dart';

/// Gradients for the page headers, all starting from the theme's deep green.
abstract final class BandColors {
  static const care = [Color(0xFF14604F), Color(0xFF1B7F78), Color(0xFF2E9A74)];
  static const schedule = [Color(0xFF17483C), Color(0xFF1C6F6A), Color(0xFF2B86A0)];
  static const journal = [Color(0xFF1F4A45), Color(0xFF41608F), Color(0xFF6F62B8)];
  static const plan = [Color(0xFF1C5A46), Color(0xFF4A7A4C), Color(0xFFA9773A)];
  static const progress = [Color(0xFF16594C), Color(0xFF2B6E8E), Color(0xFF6B5CB5)];
  static const circles = [Color(0xFF1F5546), Color(0xFF7A5A5C), Color(0xFFB8633F)];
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
        orbs: const [AppColors.moodContent, AppColors.moodHopeful, Color(0xFFF58FB0)],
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
