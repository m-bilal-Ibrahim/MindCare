import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../main.dart';
import '../../providers/onboarding_provider.dart';
import '../../widgets/common/primary_button.dart';
import '../../widgets/common/sos_button.dart';
import '../../widgets/common/step_progress_bar.dart';
import '../../widgets/motion/motion.dart';
import '../../widgets/onboarding/mood_card.dart';
import '../../widgets/onboarding/signup_band.dart';
import 'your_story_screen.dart';

class FeelingCheckinScreen extends StatelessWidget {
  const FeelingCheckinScreen({super.key});

  static const List<MoodOption> _moods = [
    MoodOption('Calm', AppColors.moodCalm),
    MoodOption('Happy', AppColors.moodContent),
    MoodOption('Stressed', AppColors.moodStressed),
    MoodOption('Anxious', AppColors.moodAnxious),
    MoodOption('Low', AppColors.moodLow),
    MoodOption('Numb', AppColors.moodNumb),
    MoodOption('Angry', AppColors.moodAngry),
    MoodOption('Hopeful', AppColors.moodHopeful),
    MoodOption('Tired', AppColors.moodTired),
  ];

  /// Continue stays pinned at the bottom (like the web sign-up), over a
  /// soft fade so the form scrolls underneath it.
  Widget _sticky(Widget button) => Container(
    padding: const EdgeInsets.fromLTRB(24, 14, 24, 16),
    decoration: BoxDecoration(
      gradient: LinearGradient(
        begin: Alignment.topCenter,
        end: Alignment.bottomCenter,
        colors: [AppColors.background.withValues(alpha: 0), AppColors.background, AppColors.background],
        stops: const [0, 0.35, 1],
      ),
    ),
    child: Row(
      children: [
        Expanded(child: button),
        const SizedBox(width: 12),
        const SosButton(),
      ],
    ),
  );

  @override
  Widget build(BuildContext context) {
    final provider = context.watch<OnboardingProvider>();
    final selectedCount = provider.data.selectedMoods.length;

    return Scaffold(
      body: SafeArea(
        child: Column(
          children: [
            Expanded(
              child: ListView(
                padding: const EdgeInsets.symmetric(horizontal: 24),
                children: cascade([
                  const SizedBox(height: 12),
                  const SignupBand(step: 2, total: 3, lead: 'How have you\n', accent: 'been feeling', tail: ' lately?'),
                  const SizedBox(height: 14),
                  const StepProgressBar(currentStep: 2, totalSteps: 3),
                  const SizedBox(height: 18),
                  Text("Pick any that fit. There's no wrong answer — and you can change this any time.", style: AppTextStyles.body()),
                  const SizedBox(height: 24),
                  GridView.builder(
                    shrinkWrap: true,
                    physics: const NeverScrollableScrollPhysics(),
                    itemCount: _moods.length,
                    gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                      crossAxisCount: 3,
                      mainAxisSpacing: 12,
                      crossAxisSpacing: 12,
                      childAspectRatio: 0.95,
                    ),
                    itemBuilder: (context, index) {
                      final mood = _moods[index];
                      final selected = provider.data.selectedMoods.contains(mood.label);
                      return MoodCard(index: index, option: mood, selected: selected, onTap: () => context.read<OnboardingProvider>().toggleMood(mood.label));
                    },
                  ),
                  const SizedBox(height: 24),
                  Container(
                    padding: const EdgeInsets.all(18),
                    decoration: BoxDecoration(color: AppColors.cardBackground, borderRadius: BorderRadius.circular(20)),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text('RIGHT NOW, HOW STRONG IS IT?', style: AppTextStyles.label()),
                        Slider(
                          value: provider.data.intensity,
                          onChanged: (value) => context.read<OnboardingProvider>().setIntensity(value),
                          // Calm green when gentle, warming to red as it gets heavier.
                          activeColor: Color.lerp(AppColors.moodCalm, AppColors.moodStressed, provider.data.intensity),
                          thumbColor: Color.lerp(AppColors.moodCalm, AppColors.moodStressed, provider.data.intensity),
                          inactiveColor: AppColors.progressTrack,
                        ),
                        Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            Text('gentle', style: AppTextStyles.body(size: 13)),
                            Text('heavy', style: AppTextStyles.body(size: 13)),
                          ],
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 12),
                ]),
              ),
            ),
            _sticky(
              PrimaryButton(
                label: selectedCount > 0 ? 'Continue · $selectedCount selected' : 'Continue',
                onPressed: () => Navigator.of(context).push(StepRoute(builder: (_) => const MobileFrame(child: YourStoryScreen()))),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
