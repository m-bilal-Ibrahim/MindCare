import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter/scheduler.dart' show Ticker;
import 'package:flutter_animate/flutter_animate.dart';

import '../../core/theme/app_colors.dart';

/// The app's motion kit, in the spirit of the marketing site: content rises
/// in, rings ripple, dots orbit, strips glide and cards respond to touch.
///
/// Everything respects the phone's "remove animations" setting: entrances
/// show at once and looping motion stays still.
class Motion {
  Motion._();

  /// Widget tests turn motion off (test/flutter_test_config.dart): looping
  /// animations never settle and delayed entrances leave timers behind.
  static bool enabled = true;

  static const easeOut = Cubic(0.22, 1, 0.36, 1);

  static bool reduced(BuildContext context) => !enabled || (MediaQuery.maybeDisableAnimationsOf(context) ?? false);

  static bool looping(BuildContext context) => !reduced(context);
}

/// Fades and rises into place, [index] steps after the first item, so a
/// list of [Reveal]s cascades in.
class Reveal extends StatelessWidget {
  const Reveal({super.key, required this.child, this.index = 0, this.step = 70, this.distance = 24});

  final Widget child;
  final int index;
  final int step;
  final double distance;

  @override
  Widget build(BuildContext context) {
    if (Motion.reduced(context)) return child;
    return child
        .animate(delay: (step * index).ms)
        .fadeIn(duration: 450.ms, curve: Motion.easeOut)
        .moveY(begin: distance, end: 0, duration: 650.ms, curve: Motion.easeOut)
        .scaleXY(begin: 0.97, end: 1, duration: 650.ms, curve: Motion.easeOut);
  }
}

/// Rings that grow out of the child and fade, like a heartbeat ripple.
class RippleRings extends StatelessWidget {
  const RippleRings({super.key, required this.child, required this.color, this.size = 120, this.rings = 3, this.period = const Duration(milliseconds: 3600)});

  final Widget child;
  final Color color;

  /// The widest a ring gets.
  final double size;
  final int rings;
  final Duration period;

  @override
  Widget build(BuildContext context) {
    final looping = Motion.looping(context);
    return SizedBox(
      width: size,
      height: size,
      child: Stack(
        alignment: Alignment.center,
        clipBehavior: Clip.none,
        children: [
          if (looping)
            for (var i = 0; i < rings; i++)
              IgnorePointer(
                child: Container(
                  width: size,
                  height: size,
                  decoration: BoxDecoration(shape: BoxShape.circle, border: Border.all(color: color, width: 1.5)),
                )
                    .animate(onPlay: (c) => c.repeat(), delay: (period.inMilliseconds * i ~/ rings).ms)
                    .scaleXY(begin: 0.35, end: 1, duration: period, curve: Curves.easeOutCubic)
                    .fadeOut(begin: 0.9, duration: period, curve: Curves.easeIn),
              ),
          child,
        ],
      ),
    );
  }
}

/// Small dots circling the child on a few tilted paths.
class OrbitDots extends StatefulWidget {
  const OrbitDots({super.key, required this.child, required this.colors, this.radius = 104, this.period = const Duration(seconds: 14)});

  final Widget child;
  final List<Color> colors;
  final double radius;
  final Duration period;

  @override
  State<OrbitDots> createState() => _OrbitDotsState();
}

class _OrbitDotsState extends State<OrbitDots> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: widget.period);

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
  Widget build(BuildContext context) {
    final n = widget.colors.length;
    return Stack(
      alignment: Alignment.center,
      clipBehavior: Clip.none,
      children: [
        widget.child,
        IgnorePointer(
          child: AnimatedBuilder(
            animation: _c,
            builder: (context, _) => Stack(
              alignment: Alignment.center,
              clipBehavior: Clip.none,
              children: [
                for (var i = 0; i < n; i++)
                  Transform.translate(
                    offset: _point(i, n),
                    child: Container(
                      width: i.isEven ? 10 : 7,
                      height: i.isEven ? 10 : 7,
                      decoration: BoxDecoration(
                        color: widget.colors[i],
                        shape: BoxShape.circle,
                        boxShadow: [BoxShadow(color: widget.colors[i].withValues(alpha: 0.5), blurRadius: 8)],
                      ),
                    ),
                  ),
              ],
            ),
          ),
        ),
      ],
    );
  }

  /// Each dot runs its own speed and direction on a slightly flattened circle.
  Offset _point(int i, int n) {
    final speed = 1 + i * 0.35;
    final dir = i.isEven ? 1 : -1;
    final a = 2 * math.pi * (_c.value * speed * dir + i / n);
    final r = widget.radius * (1 - 0.12 * i);
    return Offset(r * math.cos(a), r * 0.92 * math.sin(a));
  }
}

/// A row of chips gliding sideways forever (the site's feature strip).
class Marquee extends StatefulWidget {
  const Marquee({super.key, required this.children, this.pixelsPerSecond = 28, this.reverse = false, this.height = 40});

  final List<Widget> children;
  final double pixelsPerSecond;
  final bool reverse;
  final double height;

  @override
  State<Marquee> createState() => _MarqueeState();
}

class _MarqueeState extends State<Marquee> with SingleTickerProviderStateMixin {
  late final Ticker _ticker = createTicker(_tick);
  final _scroll = ScrollController();
  Duration _last = Duration.zero;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (Motion.looping(context)) {
      if (!_ticker.isActive) _ticker.start();
    } else {
      _ticker.stop();
    }
  }

  void _tick(Duration elapsed) {
    final dt = (elapsed - _last).inMicroseconds / 1e6;
    _last = elapsed;
    if (!_scroll.hasClients || dt <= 0 || dt > 0.25) return;
    final max = _scroll.position.maxScrollExtent;
    if (max <= 0) return;
    // The list holds the chips three times: jumping back by one copy is seamless.
    final copy = (max + _scroll.position.viewportDimension) / 3;
    var next = _scroll.offset + widget.pixelsPerSecond * dt;
    if (next >= copy) next -= copy;
    _scroll.jumpTo(next.clamp(0, max));
  }

  @override
  void dispose() {
    _ticker.dispose();
    _scroll.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final items = [...widget.children, ...widget.children, ...widget.children];
    return SizedBox(
      height: widget.height,
      child: ShaderMask(
        shaderCallback: (r) => const LinearGradient(
          colors: [Colors.transparent, Colors.black, Colors.black, Colors.transparent],
          stops: [0, 0.08, 0.92, 1],
        ).createShader(r),
        blendMode: BlendMode.dstIn,
        child: ListView.separated(
          controller: _scroll,
          reverse: widget.reverse,
          scrollDirection: Axis.horizontal,
          physics: const NeverScrollableScrollPhysics(),
          itemCount: items.length,
          separatorBuilder: (_, __) => const SizedBox(width: 10),
          itemBuilder: (_, i) => Center(child: items[i]),
        ),
      ),
    );
  }
}

/// Bars bouncing like a live signal.
class HeartbeatBars extends StatelessWidget {
  const HeartbeatBars({super.key, required this.color, this.count = 12, this.height = 28, this.barWidth = 4});

  final Color color;
  final int count;
  final double height;
  final double barWidth;

  @override
  Widget build(BuildContext context) {
    final looping = Motion.looping(context);
    return SizedBox(
      height: height,
      child: Row(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.end,
        children: [
          for (var i = 0; i < count; i++) ...[
            if (i > 0) SizedBox(width: barWidth * 0.75),
            _bar(i, looping),
          ],
        ],
      ),
    );
  }

  Widget _bar(int i, bool looping) {
    // A fixed, uneven skyline so the still version looks like a signal too.
    final rest = 0.35 + 0.5 * ((math.sin(i * 1.7) + 1) / 2);
    final bar = Container(
      width: barWidth,
      height: height * rest,
      decoration: BoxDecoration(color: color.withValues(alpha: 0.35 + 0.65 * rest), borderRadius: BorderRadius.circular(barWidth)),
    );
    if (!looping) return bar;
    return bar
        .animate(onPlay: (c) => c.repeat(reverse: true), delay: (i * 90).ms)
        .scaleY(begin: 0.45, end: 1.25, alignment: Alignment.bottomCenter, duration: (700 + (i % 4) * 120).ms, curve: Curves.easeInOut);
  }
}

/// A gentle endless bob, for floating cards and badges.
class FloatBob extends StatelessWidget {
  const FloatBob({super.key, required this.child, this.distance = 6, this.period = const Duration(seconds: 3), this.delay = Duration.zero});

  final Widget child;
  final double distance;
  final Duration period;
  final Duration delay;

  @override
  Widget build(BuildContext context) {
    if (!Motion.looping(context)) return child;
    return child
        .animate(onPlay: (c) => c.repeat(reverse: true), delay: delay)
        .moveY(begin: 0, end: -distance, duration: period, curve: Curves.easeInOut);
  }
}

/// A soft glow that breathes in and out behind the child.
class BreathingGlow extends StatelessWidget {
  const BreathingGlow({super.key, required this.child, required this.color, this.period = const Duration(milliseconds: 3200)});

  final Widget child;
  final Color color;
  final Duration period;

  @override
  Widget build(BuildContext context) {
    if (!Motion.looping(context)) return child;
    return child
        .animate(onPlay: (c) => c.repeat(reverse: true))
        .boxShadow(
          begin: BoxShadow(color: color.withValues(alpha: 0), blurRadius: 0),
          end: BoxShadow(color: color.withValues(alpha: 0.45), blurRadius: 26, spreadRadius: 2),
          borderRadius: BorderRadius.circular(999),
          duration: period,
          curve: Curves.easeInOut,
        )
        .scaleXY(begin: 1, end: 1.06, duration: period, curve: Curves.easeInOut);
  }
}

/// The card effect used across the app. Hovering (mouse or trackpad) lifts
/// the card a little and washes it with the theme colour, with a soft
/// coloured shadow and border; pressing shrinks it, then it springs back.
/// Without [onTap] it only reacts to hover and never takes taps from the
/// buttons inside it.
class PressScale extends StatefulWidget {
  const PressScale({super.key, required this.child, this.onTap, this.radius = 20, this.tint = AppColors.progressActive, this.wash = true});

  final Widget child;
  final VoidCallback? onTap;

  /// The child's corner radius, so the wash and shadow follow its shape.
  final double radius;

  /// Theme colour for the hover wash, border and shadow.
  final Color tint;

  /// False for cards that aren't one rounded box (e.g. an orb above a label):
  /// they lift and glow without the wash and border.
  final bool wash;

  @override
  State<PressScale> createState() => _PressScaleState();
}

class _PressScaleState extends State<PressScale> {
  bool _down = false;
  bool _hover = false;

  void _setDown(bool v) {
    if (_down != v) setState(() => _down = v);
  }

  void _setHover(bool v) {
    if (_hover != v) setState(() => _hover = v);
  }

  @override
  Widget build(BuildContext context) {
    final still = Motion.reduced(context);
    final tappable = widget.onTap != null;
    final radius = BorderRadius.circular(widget.radius);
    const quick = Duration(milliseconds: 220);
    final washAlpha = _down ? 0.12 : (_hover ? 0.07 : 0.0);

    Widget card = AnimatedContainer(
      duration: quick,
      curve: Motion.easeOut,
      transform: Matrix4.translationValues(0, _hover && !still ? -3 : 0, 0),
      decoration: BoxDecoration(
        borderRadius: radius,
        boxShadow: [
          BoxShadow(
            color: widget.tint.withValues(alpha: _hover ? 0.22 : 0),
            blurRadius: _hover ? 24 : 0,
            offset: Offset(0, _hover ? 10 : 0),
          ),
        ],
      ),
      child: Stack(
        children: [
          widget.child,
          if (widget.wash)
            Positioned.fill(
              child: IgnorePointer(
                child: AnimatedContainer(
                  duration: quick,
                  decoration: BoxDecoration(
                    borderRadius: radius,
                    color: widget.tint.withValues(alpha: washAlpha),
                    border: Border.all(color: widget.tint.withValues(alpha: _hover ? 0.45 : 0), width: 1.4),
                  ),
                ),
              ),
            ),
        ],
      ),
    );

    card = AnimatedScale(
      scale: _down ? 0.96 : (_hover && !still ? 1.015 : 1),
      duration: Duration(milliseconds: _down ? 90 : 260),
      curve: _down ? Curves.easeOut : Curves.elasticOut,
      child: card,
    );

    if (tappable) {
      card = GestureDetector(
        behavior: HitTestBehavior.opaque,
        onTap: widget.onTap,
        onTapDown: (_) => _setDown(true),
        onTapUp: (_) => _setDown(false),
        onTapCancel: () => _setDown(false),
        child: card,
      );
    }
    return MouseRegion(
      cursor: tappable ? SystemMouseCursors.click : MouseCursor.defer,
      onEnter: (_) => _setHover(true),
      onExit: (_) => _setHover(false),
      child: card,
    );
  }
}

/// Counts up to a number the first time it shows (e.g. 0 → 72 bpm).
class CountUp extends StatelessWidget {
  const CountUp({super.key, required this.value, required this.style, this.format});

  final int value;
  final TextStyle? style;
  final String Function(int)? format;

  @override
  Widget build(BuildContext context) {
    final text = format ?? (int v) => '$v';
    if (Motion.reduced(context)) return Text(text(value), style: style);
    return TweenAnimationBuilder<double>(
      tween: Tween(begin: 0, end: value.toDouble()),
      duration: const Duration(milliseconds: 1100),
      curve: Motion.easeOut,
      builder: (_, v, __) => Text(text(v.round()), style: style),
    );
  }
}

/// Wraps each child in a [Reveal] so a form or list cascades in; spacers
/// pass through untouched.
List<Widget> cascade(List<Widget> children, {int start = 0, int step = 55}) {
  var i = start;
  return [
    for (final c in children)
      if (c is SizedBox && c.child == null) c else Reveal(index: math.min(i++, start + 8), step: step, distance: 18, child: c),
  ];
}

/// A screen route for step-by-step flows: the next step slides in from the
/// side with a slight turn, like the web sign-up; going back reverses it.
class StepRoute<T> extends PageRouteBuilder<T> {
  StepRoute({required WidgetBuilder builder})
      : super(
          transitionDuration: const Duration(milliseconds: 520),
          reverseTransitionDuration: const Duration(milliseconds: 380),
          pageBuilder: (context, _, __) => builder(context),
          transitionsBuilder: (context, animation, secondary, child) {
            if (Motion.reduced(context)) return child;
            final inT = CurvedAnimation(parent: animation, curve: Motion.easeOut, reverseCurve: Curves.easeIn);
            final outT = CurvedAnimation(parent: secondary, curve: Curves.easeIn);
            return AnimatedBuilder(
              animation: Listenable.merge([inT, outT]),
              builder: (context, child) {
                final a = 1 - inT.value; // 1 → 0 while arriving
                final b = outT.value; // 0 → 1 while the next step covers it
                final dx = 60 * a - 60 * b;
                final turn = 0.14 * a - 0.14 * b;
                return Opacity(
                  opacity: (1 - a) * (1 - 0.6 * b),
                  child: Transform(
                    alignment: Alignment.center,
                    transform: Matrix4.identity()
                      ..setEntry(3, 2, 0.0012)
                      ..translateByDouble(dx, 0, 0, 1)
                      ..rotateY(turn),
                    child: child,
                  ),
                );
              },
              child: child,
            );
          },
        );
}

/// Three dots bouncing one after another, for "typing…".
class TypingDots extends StatelessWidget {
  const TypingDots({super.key, this.color = const Color(0xFFF28531), this.size = 7});

  final Color color;
  final double size;

  @override
  Widget build(BuildContext context) {
    final looping = Motion.looping(context);
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        for (var i = 0; i < 3; i++) ...[
          if (i > 0) SizedBox(width: size * 0.6),
          looping
              ? Container(width: size, height: size, decoration: BoxDecoration(color: color, shape: BoxShape.circle))
                  .animate(onPlay: (c) => c.repeat(), delay: (i * 160).ms)
                  .moveY(begin: 0, end: -size * 0.8, duration: 300.ms, curve: Curves.easeOut)
                  .then()
                  .moveY(begin: 0, end: size * 0.8, duration: 300.ms, curve: Curves.easeIn)
                  .then(delay: 360.ms)
              : Container(width: size, height: size, decoration: BoxDecoration(color: color.withValues(alpha: 0.6 + 0.2 * i), shape: BoxShape.circle)),
        ],
      ],
    );
  }
}

/// A glossy mood orb that floats gently; when selected it springs larger,
/// glows and sends out rings. [phase] staggers the floating of a row.
class MoodOrb extends StatelessWidget {
  const MoodOrb({super.key, required this.color, required this.selected, this.size = 46, this.phase = 0});

  final Color color;
  final bool selected;
  final double size;
  final int phase;

  @override
  Widget build(BuildContext context) {
    final highlight = Color.lerp(color, Colors.white, 0.55)!;
    Widget orb = Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        shape: BoxShape.circle,
        gradient: RadialGradient(center: const Alignment(-0.35, -0.4), radius: 0.95, colors: [highlight, color, Color.lerp(color, Colors.black, 0.18)!], stops: const [0, 0.55, 1]),
        boxShadow: [BoxShadow(color: color.withValues(alpha: selected ? 0.55 : 0.28), blurRadius: selected ? 18 : 10, offset: const Offset(0, 4))],
      ),
      // A small shine, like light on glass.
      child: Align(
        alignment: const Alignment(-0.45, -0.5),
        child: Container(
          width: size * 0.26,
          height: size * 0.16,
          decoration: BoxDecoration(color: Colors.white.withValues(alpha: 0.55), borderRadius: BorderRadius.circular(size)),
        ),
      ),
    );
    orb = AnimatedScale(
      scale: selected ? 1.14 : 1,
      duration: const Duration(milliseconds: 520),
      curve: Curves.elasticOut,
      child: orb,
    );
    if (selected) {
      orb = SizedBox(
        width: size,
        height: size,
        child: OverflowBox(
          maxWidth: size * 1.55,
          maxHeight: size * 1.55,
          child: RippleRings(size: size * 1.55, rings: 2, color: color.withValues(alpha: 0.5), period: const Duration(milliseconds: 2400), child: orb),
        ),
      );
    }
    return FloatBob(distance: 3, period: Duration(milliseconds: 2600 + phase * 230), delay: Duration(milliseconds: phase * 180), child: orb);
  }
}
