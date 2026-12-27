import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../main.dart';
import '../../widgets/motion/motion.dart';
import '../../widgets/profile/profile_widgets.dart' show ProfileTopBar;
import '../../widgets/settings/ai_training_consent_card.dart';
import '../profile/mental_health_history_screen.dart';

/// What the backend shares with a psychologist, stated as it is: there are
/// no per-item switches on the server, so none are offered here.
class PrivacyDataScreen extends StatelessWidget {
  const PrivacyDataScreen({super.key});

  static const _facts = [
    (seen: true, title: 'Daily mood', text: 'Your mood for each day, while they are your psychologist.'),
    (seen: true, title: 'Mental health history', text: 'Each time they open it, that is recorded.'),
    (seen: true, title: 'Care plan', text: 'What you mark as done, and any note you add to a task.'),
    (seen: false, title: 'Journal', text: 'Only you can ever read it.'),
  ];

  Future<void> _deleteAccount(BuildContext context) async {
    final openHistory = await showDialog<bool>(
      context: context,
      builder: (d) => AlertDialog(
        backgroundColor: AppColors.background,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
        title: const Text("Accounts can't be deleted here yet", style: TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark)),
        content: Text(
          "We're still building this, so nothing has been deleted. You can already delete your mental health history yourself.",
          style: AppTextStyles.body(size: 14),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(d, false), child: const Text('Close', style: TextStyle(color: AppColors.textMuted))),
          TextButton(
            onPressed: () => Navigator.pop(d, true),
            child: const Text('Open my history', style: TextStyle(color: AppColors.textDark, fontWeight: FontWeight.w700)),
          ),
        ],
      ),
    );
    if (openHistory == true && context.mounted) {
      Navigator.of(context).push(MaterialPageRoute(builder: (_) => const MobileFrame(child: MentalHealthHistoryScreen())));
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(24, 8, 24, 30),
          children: cascade([
            const ProfileTopBar(label: 'PRIVACY & DATA'),
            const SizedBox(height: 8),
            Text('What your psychologist sees.', style: AppTextStyles.heading(size: 26)),
            const SizedBox(height: 8),
            Text('Only the psychologist you are in care with, and only while you are.', style: AppTextStyles.body()),
            const SizedBox(height: 22),
            Container(
              decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(20)),
              child: Column(
                children: [
                  for (final (i, f) in _facts.indexed) ...[
                    if (i > 0) const Divider(height: 1, indent: 16, endIndent: 16, color: AppColors.border),
                    Padding(
                      padding: const EdgeInsets.symmetric(vertical: 14, horizontal: 16),
                      child: Row(
                        children: [
                          Icon(
                            f.seen ? Icons.visibility_outlined : Icons.lock_outline,
                            size: 20,
                            color: f.seen ? AppColors.progressActive : AppColors.programThinking,
                          ),
                          const SizedBox(width: 14),
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(f.title, style: const TextStyle(fontWeight: FontWeight.w600, color: AppColors.textDark, fontSize: 14)),
                                const SizedBox(height: 3),
                                Text(f.text, style: AppTextStyles.body(size: 12)),
                              ],
                            ),
                          ),
                          const SizedBox(width: 10),
                          Text(f.seen ? 'Can see' : 'Never', style: AppTextStyles.body(size: 12, color: AppColors.textDark, weight: FontWeight.w700)),
                        ],
                      ),
                    ),
                  ],
                ],
              ),
            ),
            const SizedBox(height: 22),
            const AiTrainingConsentCard(),
            const SizedBox(height: 22),
            PressScale(
              radius: 18,
              tint: AppColors.sos,
              onTap: () => _deleteAccount(context),
              child: Container(
                padding: const EdgeInsets.symmetric(vertical: 16),
                decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(18)),
                child: const Row(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    Icon(Icons.delete_outline, size: 18, color: AppColors.sos),
                    SizedBox(width: 10),
                    Text('Delete my account', style: TextStyle(color: AppColors.sos, fontWeight: FontWeight.w700, fontSize: 14)),
                  ],
                ),
              ),
            ),
          ]),
        ),
      ),
    );
  }
}
