import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../widgets/settings/ai_training_consent_card.dart';

class PrivacyDataScreen extends StatelessWidget {
  const PrivacyDataScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.background,
      appBar: AppBar(backgroundColor: AppColors.background, title: const Text('Privacy & data')),
      body: ListView(
        padding: const EdgeInsets.all(24),
        children: [
          Text('What others see.', style: AppTextStyles.heading(size: 26)),
          const SizedBox(height: 8),
          Text(
            'Your journal and check-in notes are only visible to you. Your current psychologist can see your moods, your mental health history and your care plan activity.',
            style: AppTextStyles.body(),
          ),
          const SizedBox(height: 20),
          const AiTrainingConsentCard(),
        ],
      ),
    );
  }
}
