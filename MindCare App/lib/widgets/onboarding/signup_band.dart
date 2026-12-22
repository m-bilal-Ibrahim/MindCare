import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

import '../motion/motion.dart';

/// Dark header of the sign-up steps, like the web sign-up: a slowly shifting
/// warm gradient, floating glossy spheres, a running heartbeat line, and the
/// step's title, which fades up each time the step changes.
class SignupBand extends StatefulWidget {
  const SignupBand({super.key, required this.step, required this.total, required this.lead, required this.accent, this.tail = ''});

  final int step;
  final int total;

  /// Title in three parts; [accent] is set in italic warm gradient.
  final String lead;
  final String accent;
  final String tail;

  @override
  State<SignupBand> createState() => _SignupBandState();
}

class _SignupBandState extends State<SignupBand> with TickerProviderStateMixin {
  late final AnimationController _drift = AnimationController(vsync: this, duration: const Duration(seconds: 14));
  late final AnimationController _beat = AnimationController(vsync: this, duration: const Duration(milliseconds: 2600));

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (Motion.looping(context)) {
      if (!_drift.isAnimating) _drift.repeat(reverse: true);
      if (!_beat.isAnimating) _beat.repeat();
    } else {
      _drift.stop();
      _beat.stop();
    }
  }

  @override
  void dispose() {
    _drift.dispose();
    _beat.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final title = GoogleFonts.playfairDisplay(fontSize: 28, height: 1.15, fontWeight: FontWeight.w600, color: Colors.white);
    return ClipRRect(
      borderRadius: BorderRadius.circular(24),
      child: AnimatedBuilder(
        animation: Listenable.merge([_drift, _beat]),
        builder: (context, child) {
          final t = Curves.easeInOut.transform(_drift.value);
          return Container(
            // Grows with long titles on narrow phones instead of overflowing.
            constraints: const BoxConstraints(minHeight: 168),
            decoration: BoxDecoration(
              gradient: LinearGradient(
                begin: Alignment(-1 + t, -1),
                end: Alignment(1 + t, 1),
                colors: const [Color(0xFF111827), Color(0xFF431407), Color(0xFF881337), Color(0xFF111827)],
                stops: const [0, 0.35, 0.65, 1],
              ),
            ),
            child: Stack(
              children: [
                _sphere(right: -18, top: -22, size: 92, phase: 0),
                _sphere(right: 70, top: 96, size: 38, phase: 1),
                _sphere(right: 18, top: 120, size: 22, phase: 2),
                Positioned(
                  left: 0,
                  right: 0,
                  bottom: 10,
                  height: 34,
                  child: CustomPaint(painter: _HeartbeatPainter(progress: _beat.value)),
                ),
                child!,
              ],
            ),
          );
        },
        child: Padding(
          padding: const EdgeInsets.fromLTRB(22, 20, 22, 52),
          child: AnimatedSwitcher(
            duration: const Duration(milliseconds: 450),
            switchInCurve: Motion.easeOut,
            transitionBuilder: (child, a) => FadeTransition(
              opacity: a,
              child: SlideTransition(
                position: Tween(begin: const Offset(0, 0.25), end: Offset.zero).animate(a),
                child: child,
              ),
            ),
            child: Column(
              key: ValueKey(widget.step),
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'STEP ${widget.step} OF ${widget.total}',
                  style: GoogleFonts.inter(fontSize: 11, letterSpacing: 2, fontWeight: FontWeight.w600, color: Colors.white.withValues(alpha: 0.7)),
                ),
                const SizedBox(height: 10),
                Text.rich(
                  TextSpan(
                    style: title,
                    children: [
                      TextSpan(text: widget.lead),
                      WidgetSpan(alignment: PlaceholderAlignment.baseline, baseline: TextBaseline.alphabetic, child: _accent(title)),
                      TextSpan(text: widget.tail),
                    ],
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  /// The italic word in the web's orange → rose → purple.
  Widget _accent(TextStyle style) => ShaderMask(
    blendMode: BlendMode.srcIn,
    shaderCallback: (r) => const LinearGradient(colors: [Color(0xFFFB923C), Color(0xFFF43F5E), Color(0xFFC084FC)]).createShader(r),
    child: Padding(
      padding: const EdgeInsets.only(right: 4),
      child: Text(widget.accent, style: style.copyWith(fontStyle: FontStyle.italic)),
    ),
  );

  Widget _sphere({required double right, required double top, required double size, required int phase}) {
    final bob = math.sin(2 * math.pi * (_drift.value * (1.5 + phase * 0.5) + phase / 3)) * (phase.isEven ? -9 : 7);
    return Positioned(
      right: right,
      top: top + bob,
      child: Container(
        width: size,
        height: size,
        decoration: const BoxDecoration(
          shape: BoxShape.circle,
          gradient: RadialGradient(
            center: Alignment(-0.4, -0.45),
            colors: [Color(0xFFFFEDD5), Color(0xFFFB923C), Color(0xFFE11D48), Color(0xFF4C0519)],
            stops: [0, 0.32, 0.72, 1],
          ),
        ),
      ),
    );
  }
}

/// A faint ECG trace with a bright pulse running along it.
class _HeartbeatPainter extends CustomPainter {
  _HeartbeatPainter({required this.progress});

  final double progress;

  Path _trace(Size s) {
    final y = s.height * 0.6;
    final p = Path()..moveTo(0, y);
    final beats = 3;
    final w = s.width / beats;
    for (var i = 0; i < beats; i++) {
      final x = i * w;
      p
        ..lineTo(x + w * 0.38, y)
        ..lineTo(x + w * 0.44, y - s.height * 0.25)
        ..lineTo(x + w * 0.5, y + s.height * 0.3)
        ..lineTo(x + w * 0.56, y - s.height * 0.6)
        ..lineTo(x + w * 0.62, y + s.height * 0.15)
        ..lineTo(x + w * 0.68, y)
        ..lineTo(x + w, y);
    }
    return p;
  }

  @override
  void paint(Canvas canvas, Size size) {
    final path = _trace(size);
    canvas.drawPath(
      path,
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = 1.4
        ..color = Colors.white.withValues(alpha: 0.12),
    );
    final metric = path.computeMetrics().first;
    final len = metric.length;
    final head = len * progress;
    final tail = math.max(0.0, head - len * 0.18);
    canvas.drawPath(
      metric.extractPath(tail, head),
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = 2
        ..strokeCap = StrokeCap.round
        ..shader = const LinearGradient(colors: [Color(0x00FB923C), Color(0xFFFB923C), Color(0xFFF43F5E)])
            .createShader(Rect.fromLTWH(tail * size.width / len, 0, (head - tail) * size.width / len + 1, size.height)),
    );
  }

  @override
  bool shouldRepaint(_HeartbeatPainter old) => old.progress != progress;
}
