import 'package:flutter/material.dart';
import 'package:flutter_animate/flutter_animate.dart';

import '../../core/theme/app_colors.dart';
import '../motion/motion.dart';

class ChatBubble extends StatelessWidget {
  const ChatBubble({super.key, required this.text, required this.isUser});
  final String text;
  final bool isUser;

  @override
  Widget build(BuildContext context) {
    final bubble = Align(
      alignment: isUser ? Alignment.centerRight : Alignment.centerLeft,
      child: Container(
        constraints: BoxConstraints(maxWidth: MediaQuery.of(context).size.width * 0.75),
        margin: const EdgeInsets.only(bottom: 14),
        padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 14),
        decoration: BoxDecoration(color: isUser ? AppColors.primaryDark : AppColors.cardBackground, borderRadius: BorderRadius.circular(20)),
        child: Text(text, style: TextStyle(color: isUser ? Colors.white : AppColors.textDark, fontSize: 15, height: 1.35)),
      ),
    );
    if (Motion.reduced(context)) return bubble;
    // Slides in from its own side and grows out of its corner.
    return bubble
        .animate()
        .fadeIn(duration: 260.ms)
        .slideX(begin: isUser ? 0.12 : -0.12, end: 0, duration: 420.ms, curve: Motion.easeOut)
        .scaleXY(begin: 0.9, end: 1, alignment: isUser ? Alignment.bottomRight : Alignment.bottomLeft, duration: 420.ms, curve: Motion.easeOut);
  }
}
