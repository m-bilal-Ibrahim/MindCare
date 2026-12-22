import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';
import '../motion/motion.dart';

class QuickReplyRow extends StatelessWidget {
  const QuickReplyRow({super.key, required this.suggestions, required this.onTap});
  final List<String> suggestions;
  final ValueChanged<String> onTap;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      height: 40,
      child: ListView.separated(
        scrollDirection: Axis.horizontal,
        itemCount: suggestions.length,
        separatorBuilder: (_, __) => const SizedBox(width: 8),
        itemBuilder: (context, index) {
          final text = suggestions[index];
          return Reveal(
            index: index + 2,
            distance: 12,
            child: PressScale(
              onTap: () => onTap(text),
              radius: 30,
              tint: const Color(0xFF8C9EEB),
              child: Container(
                padding: const EdgeInsets.symmetric(horizontal: 16),
                alignment: Alignment.center,
                decoration: BoxDecoration(
                  color: Colors.white,
                  borderRadius: BorderRadius.circular(30),
                  border: Border.all(color: AppColors.border),
                ),
                child: Text(text, style: const TextStyle(fontSize: 13, color: AppColors.textDark)),
              ),
            ),
          );
        },
      ),
    );
  }
}
