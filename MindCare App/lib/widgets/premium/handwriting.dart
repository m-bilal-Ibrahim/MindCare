import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';
import '../motion/motion.dart';

/// A pen writing two lines on the page, over and over. Still (and fully
/// written) when the phone asks for less motion.
class Handwriting extends StatefulWidget {
  const Handwriting({super.key, this.color = AppColors.progressActive});
  final Color color;

  @override
  State<Handwriting> createState() => _HandwritingState();
}

class _HandwritingState extends State<Handwriting> with SingleTickerProviderStateMixin {
  late final _pen = AnimationController(vsync: this, duration: const Duration(seconds: 6), value: 0.8);

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (!Motion.looping(context)) {
      _pen.stop();
    } else if (!_pen.isAnimating) {
      _pen.repeat();
    }
  }

  @override
  void dispose() {
    _pen.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => ExcludeSemantics(child: CustomPaint(size: const Size(180, 62), painter: _InkPainter(_pen, widget.color)));
}

class _InkPainter extends CustomPainter {
  _InkPainter(this.pen, this.color) : super(repaint: pen);
  final Animation<double> pen;
  final Color color;

  static Path _line(double width, double y, int seed) {
    final p = Path()..moveTo(0, y);
    for (var x = 0.0; x < width; x += 9) {
      final h = 5 + 7 * math.sin(x * 0.11 + seed).abs();
      p.cubicTo(x + 1, y - h, x + 7, y - h, x + 5, y);
      p.quadraticBezierTo(x + 5, y + 3, x + 9, y);
    }
    return p;
  }

  @override
  void paint(Canvas canvas, Size size) {
    final written = (pen.value / 0.75).clamp(0.0, 1.0);
    // The page is held for a moment, then fades before the next round.
    final fade = pen.value > 0.92 ? (1 - pen.value) / 0.08 : 1.0;
    final ink = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 2.2
      ..strokeCap = StrokeCap.round
      ..color = color.withValues(alpha: 0.75 * fade);
    final lines = [_line(size.width, 22, 1), _line(size.width * 0.62, 50, 4)].map((l) => l.computeMetrics().first).toList();
    var left = lines.fold(0.0, (sum, l) => sum + l.length) * written;
    Offset? tip;
    for (final l in lines) {
      if (left <= 0) break;
      final drawn = math.min(left, l.length);
      canvas.drawPath(l.extractPath(0, drawn), ink);
      tip = l.getTangentForOffset(drawn)?.position;
      left -= l.length;
    }
    if (tip != null && written < 1) canvas.drawCircle(tip, 4, Paint()..color = AppColors.moodContent);
  }

  @override
  bool shouldRepaint(_InkPainter old) => old.color != color;
}
