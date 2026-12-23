import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../../models/profile_data.dart';
import '../motion/motion.dart';

/// The friendly character a patient gets until they add a photo. Its hair,
/// clothes and colours follow [gender] (a neutral one for "other", "prefer
/// not to say" or none). It sways, blinks and smiles.
class CharacterAvatar extends StatefulWidget {
  const CharacterAvatar({super.key, required this.gender, this.size = 68});

  final Gender? gender;
  final double size;

  @override
  State<CharacterAvatar> createState() => _CharacterAvatarState();
}

class _CharacterAvatarState extends State<CharacterAvatar> with SingleTickerProviderStateMixin {
  late final _loop = AnimationController(vsync: this, duration: const Duration(seconds: 4));

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (!Motion.looping(context)) {
      _loop.stop();
    } else if (!_loop.isAnimating) {
      _loop.repeat();
    }
  }

  @override
  void dispose() {
    _loop.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final look = switch (widget.gender) {
      Gender.female => _Look.woman,
      Gender.male => _Look.man,
      _ => _Look.neutral,
    };
    return Semantics(
      image: true,
      label: 'Your character',
      child: ClipOval(
        child: AnimatedSwitcher(
          duration: const Duration(milliseconds: 350),
          transitionBuilder: (child, a) => ScaleTransition(scale: a, child: FadeTransition(opacity: a, child: child)),
          child: CustomPaint(
            key: ValueKey(look),
            size: Size.square(widget.size),
            painter: _CharacterPainter(look, _loop),
          ),
        ),
      ),
    );
  }
}

enum _Look {
  woman([Color(0xFFFFC9A8), Color(0xFFF0738A)], Color(0xFF4A2A22), Color(0xFF8A79EA)),
  man([Color(0xFFA8E0F5), Color(0xFF3C7FD6)], Color(0xFF2B211C), Color(0xFF17A67A)),
  neutral([Color(0xFFFBE0A0), Color(0xFF35B27E)], Color(0xFF5B3A29), Color(0xFFE28A4B));

  const _Look(this.background, this.hair, this.clothes);
  final List<Color> background;
  final Color hair;
  final Color clothes;
}

/// Drawn on a 100 × 100 grid and scaled to the avatar's size.
class _CharacterPainter extends CustomPainter {
  _CharacterPainter(this.look, this.loop) : super(repaint: loop);

  final _Look look;
  final Animation<double> loop;

  static const _skin = Color(0xFFF2C29B);
  static const _skinShade = Color(0xFFE0A67C);
  static const _ink = Color(0xFF2B211C);

  @override
  void paint(Canvas canvas, Size size) {
    canvas.scale(size.width / 100);
    final wave = math.sin(loop.value * 2 * math.pi);
    Paint fill(Color c) => Paint()..color = c;

    const all = Rect.fromLTWH(0, 0, 100, 100);
    canvas.drawRect(
      all,
      Paint()..shader = LinearGradient(begin: Alignment.topLeft, end: Alignment.bottomRight, colors: look.background).createShader(all),
    );
    canvas.drawCircle(Offset(20, 24 + wave * 3), 9, fill(Colors.white.withValues(alpha: 0.22)));
    canvas.drawCircle(Offset(83, 36 - wave * 4), 6, fill(Colors.white.withValues(alpha: 0.28)));

    // The whole character breathes; the head also tilts a little.
    canvas.translate(0, wave * 1.2);
    void tilted(VoidCallback draw) {
      canvas.save();
      canvas.translate(50, 66);
      canvas.rotate(wave * 0.045);
      canvas.translate(-50, -66);
      draw();
      canvas.restore();
    }

    if (look == _Look.woman) {
      tilted(() => canvas.drawRRect(RRect.fromLTRBR(26, 22, 74, 84, const Radius.circular(24)), fill(look.hair)));
    }

    canvas.drawRRect(RRect.fromLTRBR(43, 60, 57, 80, const Radius.circular(6)), fill(_skinShade));
    canvas.drawRRect(RRect.fromLTRBR(18, 76, 82, 130, const Radius.circular(26)), fill(look.clothes));
    canvas.drawOval(const Rect.fromLTWH(41, 70, 18, 13), fill(_skinShade));

    tilted(() {
      canvas.drawCircle(const Offset(30.5, 49), 4.5, fill(_skinShade));
      canvas.drawCircle(const Offset(69.5, 49), 4.5, fill(_skinShade));
      canvas.drawOval(const Rect.fromLTRB(31, 25, 69, 71), fill(_skin));
      _hair(canvas, fill(look.hair));
      _face(canvas, fill);
    });
  }

  void _hair(Canvas canvas, Paint p) {
    switch (look) {
      case _Look.woman:
        // Side-parted fringe over the long hair behind.
        canvas.drawPath(
          Path()
            ..moveTo(29, 50)
            ..cubicTo(26, 14, 74, 14, 71, 50)
            ..cubicTo(68, 38, 58, 33, 46, 30)
            ..cubicTo(42, 38, 34, 40, 29, 50),
          p,
        );
      case _Look.man:
        canvas.drawPath(
          Path()
            ..moveTo(30, 45)
            ..cubicTo(26, 22, 40, 14, 54, 17)
            ..cubicTo(68, 15, 74, 28, 70, 45)
            ..cubicTo(68, 37, 65, 34, 60, 33)
            ..cubicTo(52, 37, 40, 36, 35, 34)
            ..cubicTo(32, 37, 31, 41, 30, 45),
          p,
        );
      case _Look.neutral:
        for (final (x, y, r) in const [(33.0, 34.0, 8.0), (40.0, 26.0, 9.0), (51.0, 23.0, 10.0), (61.0, 27.0, 9.0), (67.0, 35.0, 8.0)]) {
          canvas.drawCircle(Offset(x, y), r, p);
        }
    }
  }

  void _face(Canvas canvas, Paint Function(Color) fill) {
    // Two quick blinks per loop.
    final t = loop.value;
    final blink = math.min((t - 0.42).abs(), (t - 0.88).abs());
    final open = (blink / 0.025).clamp(0.12, 1.0);
    for (final x in const [42.0, 58.0]) {
      canvas.drawOval(Rect.fromCenter(center: Offset(x, 49), width: 5, height: 6.4 * open), fill(_ink));
      if (open > 0.6) canvas.drawCircle(Offset(x + 1, 47.6), 1, fill(Colors.white));
    }
    final line = Paint()
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round
      ..strokeWidth = 1.7
      ..color = look.hair;
    canvas.drawArc(const Rect.fromLTWH(37.5, 40, 9, 6), math.pi * 1.15, math.pi * 0.7, false, line);
    canvas.drawArc(const Rect.fromLTWH(53.5, 40, 9, 6), math.pi * 1.15, math.pi * 0.7, false, line);
    canvas.drawCircle(const Offset(37, 56.5), 3.4, fill(const Color(0x66F0738A)));
    canvas.drawCircle(const Offset(63, 56.5), 3.4, fill(const Color(0x66F0738A)));
    canvas.drawArc(
      const Rect.fromLTWH(43, 52, 14, 11),
      math.pi * 0.12,
      math.pi * 0.76,
      false,
      line
        ..color = const Color(0xFFB4534A)
        ..strokeWidth = 2,
    );
  }

  @override
  bool shouldRepaint(_CharacterPainter old) => old.look != look;
}
