import 'dart:async';
import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../models/breathing_data.dart';
import '../../widgets/care/breathing_circle_animation.dart';
import '../../widgets/common/primary_button.dart';
import '../../widgets/motion/motion.dart';

class BreathingPlayerScreen extends StatefulWidget {
  const BreathingPlayerScreen({super.key, required this.pattern});
  final BreathingPattern pattern;

  @override
  State<BreathingPlayerScreen> createState() => _BreathingPlayerScreenState();
}

class _BreathingPlayerScreenState extends State<BreathingPlayerScreen> {
  late int _remainingSeconds;
  Timer? _timer;
  bool _isPaused = false;
  bool _isComplete = false;
  BreathPhase _phase = BreathPhase.inhale;

  @override
  void initState() {
    super.initState();
    _remainingSeconds = widget.pattern.totalSeconds;
    _startTimer();
  }

  void _startTimer() {
    _timer = Timer.periodic(const Duration(seconds: 1), (_) {
      if (_isPaused) return;
      setState(() {
        if (_remainingSeconds <= 1) {
          _remainingSeconds = 0;
          _isComplete = true;
          _timer?.cancel();
        } else {
          _remainingSeconds--;
        }
      });
    });
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  String get _formattedTime {
    final m = (_remainingSeconds ~/ 60).toString().padLeft(2, '0');
    final s = (_remainingSeconds % 60).toString().padLeft(2, '0');
    return '$m:$s';
  }

  @override
  Widget build(BuildContext context) {
    final color = _isComplete ? AppColors.moodHopeful : _phase.color;
    return Scaffold(
      // The app's cream, washed with the colour of the current breath.
      body: AnimatedContainer(
        duration: const Duration(milliseconds: 1400),
        curve: Curves.easeInOut,
        decoration: BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.topCenter,
            end: Alignment.bottomCenter,
            colors: [AppColors.background, Color.lerp(AppColors.background, color, 0.2)!, Color.lerp(AppColors.background, color, 0.42)!],
          ),
        ),
        child: SafeArea(
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 24),
            child: AnimatedSwitcher(
              duration: const Duration(milliseconds: 600),
              switchInCurve: Motion.easeOut,
              child: _isComplete ? _buildComplete(context) : _buildActive(),
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildActive() {
    final total = widget.pattern.totalSeconds;
    final label = _isPaused ? 'Paused' : _phase.label;
    return LayoutBuilder(
      key: const ValueKey('active'),
      builder: (context, box) => Column(
        children: [
          Row(
            children: [
              IconButton(
                tooltip: 'Close',
                onPressed: () => Navigator.of(context).maybePop(),
                icon: const Icon(Icons.close, color: AppColors.textDark),
              ),
              Expanded(
                child: Text(widget.pattern.title.toUpperCase(), textAlign: TextAlign.center, style: AppTextStyles.label()),
              ),
              const SizedBox(width: 48),
            ],
          ),
          const Spacer(),
          Reveal(
            child: AnimatedOpacity(
              opacity: _isPaused ? 0.6 : 1,
              duration: const Duration(milliseconds: 300),
              child: BreathingCircleAnimation(
                pattern: widget.pattern,
                isPaused: _isPaused,
                size: math.min(310, math.min(box.maxWidth, box.maxHeight * 0.46)),
                onPhaseChanged: (phase) => setState(() => _phase = phase),
              ),
            ),
          ),
          const SizedBox(height: 28),
          AnimatedSwitcher(
            duration: const Duration(milliseconds: 500),
            reverseDuration: Duration.zero, // the old word must not show through the new one
            switchInCurve: Motion.easeOut,
            transitionBuilder: (child, a) => FadeTransition(
              opacity: a,
              child: SlideTransition(position: Tween(begin: const Offset(0, 0.4), end: Offset.zero).animate(a), child: child),
            ),
            child: Text(label, key: ValueKey('$label-${_phase.name}'), style: AppTextStyles.heading(size: 30)),
          ),
          const SizedBox(height: 8),
          Text(widget.pattern.subtitle, textAlign: TextAlign.center, style: AppTextStyles.body(size: 13, color: AppColors.textDark)),
          const Spacer(),
          Text(_formattedTime, style: AppTextStyles.body(size: 18, color: AppColors.textDark, weight: FontWeight.w700)),
          const SizedBox(height: 16),
          Semantics(
            button: true,
            label: _isPaused ? 'Resume' : 'Pause',
            child: PressScale(
              radius: 40,
              tint: _phase.color,
              onTap: () => setState(() => _isPaused = !_isPaused),
              child: SizedBox.square(
                dimension: 76,
                child: Stack(
                  alignment: Alignment.center,
                  children: [
                    // How much of the session is done.
                    TweenAnimationBuilder<double>(
                      tween: Tween(end: total == 0 ? 0 : 1 - _remainingSeconds / total),
                      duration: const Duration(seconds: 1),
                      builder: (_, v, __) => SizedBox.square(
                        dimension: 72,
                        child: CircularProgressIndicator(value: v, strokeWidth: 4, color: AppColors.primaryDark, backgroundColor: Colors.white.withValues(alpha: 0.7)),
                      ),
                    ),
                    Container(
                      width: 56,
                      height: 56,
                      decoration: const BoxDecoration(color: AppColors.primaryDark, shape: BoxShape.circle),
                      child: AnimatedSwitcher(
                        duration: const Duration(milliseconds: 250),
                        transitionBuilder: (child, a) => ScaleTransition(scale: a, child: child),
                        child: Icon(_isPaused ? Icons.play_arrow_rounded : Icons.pause_rounded, key: ValueKey(_isPaused), color: Colors.white, size: 30),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
          const SizedBox(height: 28),
        ],
      ),
    );
  }

  Widget _buildComplete(BuildContext context) {
    final minutes = widget.pattern.totalSeconds ~/ 60;
    return Column(
      key: const ValueKey('complete'),
      mainAxisAlignment: MainAxisAlignment.center,
      children: cascade([
        RippleRings(
          color: AppColors.moodHopeful,
          size: 190,
          child: Container(
            width: 104,
            height: 104,
            decoration: const BoxDecoration(
              gradient: LinearGradient(begin: Alignment.topLeft, end: Alignment.bottomRight, colors: [AppColors.moodHopeful, AppColors.progressActive]),
              shape: BoxShape.circle,
            ),
            child: const Icon(Icons.check_rounded, color: Colors.white, size: 52),
          ),
        ),
        const SizedBox(height: 28),
        Text('Well done.', style: AppTextStyles.heading(size: 32)),
        const SizedBox(height: 10),
        Text(
          minutes < 1 ? 'You just took a moment to settle your body.' : 'You just spent $minutes ${minutes == 1 ? 'minute' : 'minutes'} settling your body.',
          textAlign: TextAlign.center,
          style: AppTextStyles.body(color: AppColors.textDark),
        ),
        const SizedBox(height: 40),
        PrimaryButton(label: 'Done', icon: null, onPressed: () => Navigator.of(context).maybePop()),
      ], step: 120),
    );
  }
}
