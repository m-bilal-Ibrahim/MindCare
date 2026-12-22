import 'package:flutter/material.dart';
import 'package:flutter_animate/flutter_animate.dart';

import '../../core/theme/app_colors.dart';
import '../motion/motion.dart';

/// Sign-up progress: a warm gradient fill that grows from the previous step
/// to this one, with a shine sweeping across it, like the web sign-up.
class StepProgressBar extends StatelessWidget {
  const StepProgressBar({super.key, required this.currentStep, required this.totalSteps});
  final int currentStep;
  final int totalSteps;

  @override
  Widget build(BuildContext context) {
    final to = currentStep / totalSteps;
    final from = Motion.reduced(context) ? to : (currentStep - 1) / totalSteps;
    return Row(
      children: [
        Expanded(
          child: ClipRRect(
            borderRadius: BorderRadius.circular(6),
            child: Container(
              height: 6,
              color: AppColors.progressTrack,
              child: TweenAnimationBuilder<double>(
                tween: Tween(begin: from, end: to),
                duration: const Duration(milliseconds: 650),
                curve: const Cubic(0.16, 1, 0.3, 1),
                builder: (context, v, _) => FractionallySizedBox(alignment: Alignment.centerLeft, widthFactor: v, child: _fill(context)),
              ),
            ),
          ),
        ),
        const SizedBox(width: 12),
        Text('$currentStep / $totalSteps', style: const TextStyle(color: AppColors.textMuted, fontSize: 13)),
      ],
    );
  }

  Widget _fill(BuildContext context) {
    final bar = Container(
      decoration: const BoxDecoration(gradient: LinearGradient(colors: [Color(0xFFF97316), Color(0xFFF43F5E), Color(0xFFA855F7)])),
    );
    if (!Motion.looping(context)) return bar;
    return bar.animate(onPlay: (c) => c.repeat()).shimmer(duration: 1800.ms, delay: 1200.ms, color: Colors.white.withValues(alpha: 0.7));
  }
}
