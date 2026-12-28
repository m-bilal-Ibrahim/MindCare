import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../motion/motion.dart';
import '../onboarding/signup_band.dart' show HeartbeatPainter;

/// Runs [builder] with a value that loops from 0 to 1; still at 0 when the
/// phone asks for less motion.
class _Loop extends StatefulWidget {
  const _Loop({required this.period, required this.builder});
  final Duration period;
  final Widget Function(double t) builder;

  @override
  State<_Loop> createState() => _LoopState();
}

class _LoopState extends State<_Loop> with SingleTickerProviderStateMixin {
  late final _c = AnimationController(vsync: this, duration: widget.period);

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (!Motion.looping(context)) {
      _c.stop();
    } else if (!_c.isAnimating) {
      _c.repeat();
    }
  }

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => AnimatedBuilder(animation: _c, builder: (_, __) => widget.builder(_c.value));
}

/// A heartbeat trace with a bright pulse running along it. Decoration: it
/// shows no reading.
class PulseLine extends StatelessWidget {
  const PulseLine({super.key, this.height = 64});
  final double height;

  @override
  Widget build(BuildContext context) => ExcludeSemantics(
        child: _Loop(
          period: const Duration(milliseconds: 3200),
          builder: (t) => CustomPaint(size: Size(double.infinity, height), painter: HeartbeatPainter(progress: t)),
        ),
      );
}

/// A heart that beats: two quick swells, then a rest.
class BeatingHeart extends StatelessWidget {
  const BeatingHeart({super.key, required this.color, this.size = 20});
  final Color color;
  final double size;

  @override
  Widget build(BuildContext context) => _Loop(
        period: const Duration(milliseconds: 1100),
        builder: (t) {
          double swell(double at) => math.exp(-math.pow((t - at) / 0.06, 2).toDouble());
          return Transform.scale(scale: 1 + 0.28 * swell(0.14) + 0.18 * swell(0.36), child: Icon(Icons.favorite, color: color, size: size));
        },
      );
}

/// Air moving in and out, as slowly as a calm breath.
class FlowingAir extends StatelessWidget {
  const FlowingAir({super.key, required this.color, this.size = 20});
  final Color color;
  final double size;

  @override
  Widget build(BuildContext context) => _Loop(
        period: const Duration(seconds: 5),
        builder: (t) {
          final breath = math.sin(t * 2 * math.pi);
          return Transform.translate(
            offset: Offset(3 * breath, 0),
            child: Transform.scale(scale: 1 + 0.12 * breath, child: Icon(Icons.air, color: color, size: size)),
          );
        },
      );
}

/// Someone walking: a small bounce and sway with each step.
class WalkingSteps extends StatelessWidget {
  const WalkingSteps({super.key, required this.color, this.size = 20});
  final Color color;
  final double size;

  @override
  Widget build(BuildContext context) => _Loop(
        period: const Duration(milliseconds: 1000),
        builder: (t) => Transform.translate(
          offset: Offset(1.5 * math.sin(t * 2 * math.pi), -3 * math.sin(t * 2 * math.pi).abs()),
          child: Transform.rotate(angle: 0.08 * math.sin(t * 2 * math.pi), child: Icon(Icons.directions_walk, color: color, size: size)),
        ),
      );
}
