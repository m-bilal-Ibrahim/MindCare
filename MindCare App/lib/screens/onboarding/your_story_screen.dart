import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../providers/onboarding_provider.dart';
import '../../providers/profile_provider.dart';
import '../../core/services/api_client.dart';
import '../../core/utils/app_feedback.dart';
import '../../models/profile_data.dart';
import '../../widgets/common/primary_button.dart';
import '../../widgets/common/step_progress_bar.dart';
import '../../widgets/motion/motion.dart';
import '../../widgets/onboarding/selectable_chip.dart';
import '../../widgets/onboarding/signup_band.dart';

class YourStoryScreen extends StatefulWidget {
  const YourStoryScreen({super.key});

  @override
  State<YourStoryScreen> createState() => _YourStoryScreenState();
}

class _YourStoryScreenState extends State<YourStoryScreen> {
  static const _concerns = [
    'Anxiety',
    'Depression',
    'Sleep',
    'Stress',
    'Burnout',
    'Relationships',
    'Grief',
    'Self-esteem',
    'Trauma',
    'Addiction',
    'Family',
    'Identity',
    'Work',
    'Body image',
    'Faith',
  ];

  bool _submitting = false;

  Future<void> _finishSetup(OnboardingProvider provider) async {
    setState(() => _submitting = true);
    final data = provider.data;
    final profile = context.read<ProfileProvider>();
    try {
      final known = await profile.specializations();
      final history = MentalHealthHistory(
        concerns: [for (final s in known) if (data.concerns.any((c) => c.toLowerCase() == s.name.toLowerCase())) s],
        previousTherapy: switch (data.therapistHistory) { null => null, 'Never' => HistoryAnswer.no, _ => HistoryAnswer.yes },
        currentMedication: switch (data.onMedication) { null => null, true => HistoryAnswer.yes, false => HistoryAnswer.no },
      );
      final skippedAll = history.concerns.isEmpty && history.previousTherapy == null && history.currentMedication == null;
      final error = skippedAll ? null : await profile.saveHistory(history);
      if (error != null && mounted) showMessage(context, "Your answers weren't saved. You can add them in Me → Mental health history.");
    } on ApiException catch (_) {
      if (mounted) showMessage(context, "Your answers weren't saved. You can add them in Me → Mental health history.");
    }
    if (!mounted) return;
    setState(() => _submitting = false);
    Navigator.of(context).pushNamedAndRemoveUntil('/home', (route) => false);
  }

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
    child: button,
  );

  @override
  Widget build(BuildContext context) {
    final provider = context.watch<OnboardingProvider>();

    return Scaffold(
      body: SafeArea(
        child: Column(
          children: [
            Expanded(
              child: ListView(
                padding: const EdgeInsets.symmetric(horizontal: 24),
                children: cascade([
                  const SizedBox(height: 12),
                  const SignupBand(step: 3, total: 3, lead: 'A little about\n', accent: 'your story.'),
                  const SizedBox(height: 14),
                  const StepProgressBar(currentStep: 3, totalSteps: 3),
                  const SizedBox(height: 18),
                  Text('This helps us match you with the right care. You can skip anything.', style: AppTextStyles.body()),
                  const SizedBox(height: 24),
                  Text('SPOKEN WITH A THERAPIST BEFORE?', style: AppTextStyles.label()),
                  const SizedBox(height: 10),
                  Container(
                    padding: const EdgeInsets.all(6),
                    decoration: BoxDecoration(color: AppColors.progressTrack.withOpacity(0.5), borderRadius: BorderRadius.circular(18)),
                    child: Builder(
                      builder: (context) {
                        const options = ['Never', 'Yes, once or twice', 'In therapy now'];
                        final at = options.indexWhere((o) => o == provider.data.therapistHistory);
                        return Stack(
                          children: [
                            if (at >= 0)
                              Positioned.fill(
                                child: AnimatedAlign(
                                  alignment: Alignment(-1 + at * 1.0, 0),
                                  duration: const Duration(milliseconds: 360),
                                  curve: Motion.easeOut,
                                  child: FractionallySizedBox(
                                    widthFactor: 1 / 3,
                                    child: Container(
                                      margin: const EdgeInsets.symmetric(horizontal: 3),
                                      decoration: BoxDecoration(
                                        color: Colors.white,
                                        borderRadius: BorderRadius.circular(14),
                                        boxShadow: [BoxShadow(color: Colors.black.withValues(alpha: 0.06), blurRadius: 8, offset: const Offset(0, 2))],
                                      ),
                                    ),
                                  ),
                                ),
                              ),
                            Row(
                              children: options.map((option) {
                                final selected = provider.data.therapistHistory == option;
                                return Expanded(
                                  child: GestureDetector(
                                    behavior: HitTestBehavior.opaque,
                                    onTap: () => context.read<OnboardingProvider>().setTherapistHistory(option),
                                    child: Padding(
                                      padding: const EdgeInsets.symmetric(vertical: 14, horizontal: 3),
                                      child: AnimatedDefaultTextStyle(
                                        duration: const Duration(milliseconds: 220),
                                        textAlign: TextAlign.center,
                                        style: TextStyle(fontSize: 13, fontWeight: selected ? FontWeight.w700 : FontWeight.w500, color: AppColors.textDark),
                                        child: Text(option, textAlign: TextAlign.center),
                                      ),
                                    ),
                                  ),
                                );
                              }).toList(),
                            ),
                          ],
                        );
                      },
                    ),
                  ),
                  const SizedBox(height: 18),
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 16),
                    decoration: BoxDecoration(color: AppColors.cardBackground, borderRadius: BorderRadius.circular(18)),
                    child: Row(
                      children: [
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              const Text(
                                'Currently on medication',
                                style: TextStyle(fontWeight: FontWeight.w600, color: AppColors.textDark),
                              ),
                              const SizedBox(height: 2),
                              Text('For mental health (optional)', style: AppTextStyles.body(size: 13)),
                            ],
                          ),
                        ),
                        Switch(
                          value: provider.data.onMedication ?? false,
                          activeColor: AppColors.primaryDark,
                          onChanged: (value) => context.read<OnboardingProvider>().setOnMedication(value),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 22),
                  Text("WHAT'S BEEN ON YOUR MIND?", style: AppTextStyles.label()),
                  const SizedBox(height: 12),
                  Wrap(
                    spacing: 10,
                    runSpacing: 10,
                    children: _concerns.asMap().entries.map((e) {
                      final concern = e.value;
                      final selected = provider.data.concerns.contains(concern);
                      return SelectableChip(
                        index: e.key,
                        label: concern,
                        selected: selected,
                        onTap: () => context.read<OnboardingProvider>().toggleConcern(concern),
                      );
                    }).toList(),
                  ),
                  const SizedBox(height: 22),
                  Container(
                    padding: const EdgeInsets.all(16),
                    decoration: BoxDecoration(color: AppColors.infoBoxBackground, borderRadius: BorderRadius.circular(16)),
                    child: Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Icon(Icons.shield_outlined, size: 18, color: AppColors.infoBoxText),
                        const SizedBox(width: 10),
                        Expanded(
                          child: RichText(
                            text: const TextSpan(
                              style: TextStyle(color: AppColors.infoBoxText, fontSize: 13, height: 1.4),
                              children: [
                                TextSpan(
                                  text: 'End-to-end private. ',
                                  style: TextStyle(fontWeight: FontWeight.w700),
                                ),
                                TextSpan(text: 'Your answers are encrypted. Only the therapist you choose can see them.'),
                              ],
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 12),
                ]),
              ),
            ),
            _sticky(PrimaryButton(label: 'Finish setup', icon: null, loading: _submitting, onPressed: () => _finishSetup(context.read<OnboardingProvider>()))),
          ],
        ),
      ),
    );
  }
}
