import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';
import '../../models/breathing_data.dart';
import '../motion/motion.dart';

enum BreathPhase {
  inhale('Breathe in', AppColors.moodHopeful),
  hold('Hold', AppColors.programThinking),
  exhale('Breathe out', AppColors.moodLow),
  rest('Hold', AppColors.reflectGradientEnd);

  const BreathPhase(this.label, this.color);
  final String label;
  final Color color;
}

/// A flower of light that opens as you breathe in and folds as you breathe
/// out, with the seconds left in each phase in its centre. Its colour changes
/// with the phase, sparks flow in and out with the breath, and the ring
/// around it shows where you are in the cycle.
class BreathingCircleAnimation extends StatefulWidget {
  const BreathingCircleAnimation({super.key, required this.pattern, required this.isPaused, required this.onPhaseChanged, this.size = 300});

  final BreathingPattern pattern;
  final bool isPaused;
  final ValueChanged<BreathPhase> onPhaseChanged;
  final double size;

  @override
  State<BreathingCircleAnimation> createState() => _BreathingCircleAnimationState();
}

class _BreathingCircleAnimationState extends State<BreathingCircleAnimation> with SingleTickerProviderStateMixin {
  late final AnimationController _controller;
  late final List<(BreathPhase, int)> _phases;
  BreathPhase? _last;

  @override
  void initState() {
    super.initState();
    final p = widget.pattern;
    _phases = [
      for (final e in [(BreathPhase.inhale, p.inhale), (BreathPhase.hold, p.hold1), (BreathPhase.exhale, p.exhale), (BreathPhase.rest, p.hold2)])
        if (e.$2 > 0) e,
    ];
    _controller = AnimationController(vsync: this, duration: Duration(seconds: p.cycleSeconds))..addListener(_onTick);
    if (!widget.isPaused) _controller.repeat();
  }

  /// Which phase the cycle is in, and how many seconds into it.
  (int, double) get _now {
    var into = _controller.value * widget.pattern.cycleSeconds;
    for (var i = 0; i < _phases.length; i++) {
      if (into < _phases[i].$2) return (i, into);
      into -= _phases[i].$2;
    }
    return (_phases.length - 1, _phases.last.$2.toDouble());
  }

  void _onTick() {
    final phase = _phases[_now.$1].$1;
    if (phase == _last) return;
    _last = phase;
    widget.onPhaseChanged(phase);
  }

  @override
  void didUpdateWidget(covariant BreathingCircleAnimation oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.isPaused && _controller.isAnimating) {
      _controller.stop();
    } else if (!widget.isPaused && !_controller.isAnimating) {
      _controller.repeat();
    }
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final reduced = Motion.reduced(context);
    return SizedBox.square(
      dimension: widget.size,
      child: AnimatedBuilder(
        animation: _controller,
        builder: (context, _) {
          final (index, into) = _now;
          final (phase, seconds) = _phases[index];
          final t = (into / seconds).clamp(0.0, 1.0);
          final eased = Curves.easeInOut.transform(t);
          final open = switch (phase) {
            BreathPhase.inhale => eased,
            BreathPhase.hold => 1.0,
            BreathPhase.exhale => 1 - eased,
            BreathPhase.rest => 0.0,
          };
          // Blend from the previous phase's colour over the first second.
          final before = _phases[(index - 1) % _phases.length].$1.color;
          final color = Color.lerp(before, phase.color, Curves.easeOut.transform(into.clamp(0.0, 1.0)))!;
          final left = math.max(1, (seconds - into).ceil());

          return CustomPaint(
            painter: _FlowerPainter(
              open: open,
              color: color,
              phase: phase,
              phaseT: t,
              cycleT: _controller.value,
              segments: _phases,
              still: reduced,
            ),
            child: Center(
              child: AnimatedSwitcher(
                duration: Duration(milliseconds: reduced ? 0 : 320),
                // Only the size bounces: easeOutBack goes past 1, which a fade can't take.
                transitionBuilder: (child, a) => FadeTransition(
                  opacity: CurvedAnimation(parent: a, curve: Curves.easeOut),
                  child: ScaleTransition(scale: Tween(begin: 0.5, end: 1.0).animate(CurvedAnimation(parent: a, curve: Curves.easeOutBack)), child: child),
                ),
                child: Text(
                  '$left',
                  key: ValueKey('$index-$left'),
                  style: TextStyle(
                    color: Colors.white,
                    fontSize: widget.size * 0.17,
                    fontWeight: FontWeight.w700,
                    shadows: [Shadow(color: AppColors.primaryDark.withValues(alpha: 0.45), blurRadius: 12)],
                  ),
                ),
              ),
            ),
          );
        },
      ),
    );
  }
}

class _FlowerPainter extends CustomPainter {
  _FlowerPainter({
    required this.open,
    required this.color,
    required this.phase,
    required this.phaseT,
    required this.cycleT,
    required this.segments,
    required this.still,
  });

  /// 0 folded, 1 fully open.
  final double open;
  final Color color;
  final BreathPhase phase;
  final double phaseT;
  final double cycleT;
  final List<(BreathPhase, int)> segments;
  final bool still;

  static const _petals = 8;

  @override
  void paint(Canvas canvas, Size size) {
    final c = size.center(Offset.zero);
    final half = size.width / 2;
    final flower = half * (0.42 + 0.4 * open);

    // Soft glow.
    final glow = Rect.fromCircle(center: c, radius: half * (0.7 + 0.3 * open));
    canvas.drawCircle(
      c,
      glow.width / 2,
      Paint()..shader = RadialGradient(colors: [color.withValues(alpha: 0.4), color.withValues(alpha: 0)]).createShader(glow),
    );

    _ring(canvas, c, half - 6);
    if (!still) _sparks(canvas, c, half);

    // Petals: overlapping circles that spread and turn as the flower opens.
    final turn = open * math.pi / 4;
    final petal = flower * 0.52;
    for (var i = 0; i < _petals; i++) {
      final a = turn + i * 2 * math.pi / _petals;
      final p = c + Offset(math.cos(a), math.sin(a)) * (flower - petal);
      final tint = Color.lerp(color, i.isEven ? AppColors.moodNumb : AppColors.moodHopeful, 0.3)!;
      canvas.drawCircle(p, petal, Paint()..color = tint.withValues(alpha: 0.34));
    }

    final core = Rect.fromCircle(center: c, radius: flower * 0.56);
    canvas.drawCircle(
      c,
      core.width / 2,
      Paint()
        ..shader = RadialGradient(
          center: const Alignment(-0.35, -0.4),
          colors: [Color.lerp(color, Colors.white, 0.45)!, color, Color.lerp(color, AppColors.primaryDark, 0.35)!],
          stops: const [0, 0.55, 1],
        ).createShader(core),
    );
  }

  /// One arc per phase, filled as the cycle goes round.
  void _ring(Canvas canvas, Offset c, double radius) {
    final total = segments.fold(0, (sum, s) => sum + s.$2);
    final rect = Rect.fromCircle(center: c, radius: radius);
    const gap = 0.09;
    var from = 0.0;
    for (final (phase, seconds) in segments) {
      final share = seconds / total;
      final start = -math.pi / 2 + from * 2 * math.pi + gap / 2;
      final sweep = share * 2 * math.pi - gap;
      final paint = Paint()
        ..style = PaintingStyle.stroke
        ..strokeCap = StrokeCap.round
        ..strokeWidth = 6;
      canvas.drawArc(rect, start, sweep, false, paint..color = phase.color.withValues(alpha: 0.2));
      final done = ((cycleT - from) / share).clamp(0.0, 1.0);
      if (done > 0) canvas.drawArc(rect, start, sweep * done, false, paint..color = phase.color);
      from += share;
    }
  }

  /// Sparks drift in on the inhale and out on the exhale.
  void _sparks(Canvas canvas, Offset c, double half) {
    if (phase != BreathPhase.inhale && phase != BreathPhase.exhale) return;
    for (var i = 0; i < 18; i++) {
      final flow = (phaseT * 1.6 + i * 0.37) % 1.0;
      final distance = phase == BreathPhase.inhale ? 1 - flow : flow;
      final a = i * 2.399; // golden angle: evenly scattered
      final p = c + Offset(math.cos(a), math.sin(a)) * half * (0.35 + 0.55 * distance);
      canvas.drawCircle(p, 1.6 + (i % 3) * 0.9, Paint()..color = color.withValues(alpha: 0.75 * math.sin(flow * math.pi)));
    }
  }

  @override
  bool shouldRepaint(_FlowerPainter old) => old.cycleT != cycleT || old.color != color;
}
