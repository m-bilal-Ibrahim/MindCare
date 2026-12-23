import 'dart:math' as math;

import 'package:flutter/material.dart';

import 'motion.dart';

/// A coloured card whose gradient slowly shifts while soft orbs drift behind
/// the content.
class DriftBand extends StatefulWidget {
  const DriftBand({super.key, required this.colors, required this.orbs, required this.child, this.padding = const EdgeInsets.all(20)});

  final List<Color> colors;
  final List<Color> orbs;
  final Widget child;
  final EdgeInsets padding;

  @override
  State<DriftBand> createState() => _DriftBandState();
}

class _DriftBandState extends State<DriftBand> with SingleTickerProviderStateMixin {
  late final _drift = AnimationController(vsync: this, duration: const Duration(seconds: 12));

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (!Motion.looping(context)) {
      _drift.stop();
    } else if (!_drift.isAnimating) {
      _drift.repeat();
    }
  }

  @override
  void dispose() {
    _drift.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return ClipRRect(
      borderRadius: BorderRadius.circular(24),
      child: CustomPaint(
        painter: _DriftPainter(widget.colors, widget.orbs, _drift),
        child: Padding(padding: widget.padding, child: widget.child),
      ),
    );
  }
}

class _DriftPainter extends CustomPainter {
  _DriftPainter(this.colors, this.orbs, this.drift) : super(repaint: drift);

  final List<Color> colors;
  final List<Color> orbs;
  final Animation<double> drift;

  @override
  void paint(Canvas canvas, Size size) {
    final a = drift.value * 2 * math.pi;
    final rect = Offset.zero & size;
    canvas.drawRect(
      rect,
      Paint()
        ..shader = LinearGradient(
          begin: Alignment(-1 + 0.4 * math.sin(a), -1),
          end: Alignment(1, 1 + 0.4 * math.cos(a)),
          colors: colors,
        ).createShader(rect),
    );
    for (final (i, c) in orbs.indexed) {
      final phase = a + i * 2.1;
      final r = size.height * (0.42 - i * 0.09);
      final center = Offset(size.width * (0.92 - i * 0.3) + 14 * math.cos(phase), size.height * (i.isEven ? 0.1 : 0.95) + 12 * math.sin(phase));
      canvas.drawCircle(
        center,
        r,
        Paint()..shader = RadialGradient(colors: [c.withValues(alpha: 0.75), c.withValues(alpha: 0)]).createShader(Rect.fromCircle(center: center, radius: r)),
      );
    }
  }

  @override
  bool shouldRepaint(_DriftPainter old) => old.colors != colors || old.orbs != orbs;
}
