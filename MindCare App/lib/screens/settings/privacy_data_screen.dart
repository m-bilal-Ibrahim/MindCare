import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/app_feedback.dart';
import '../../widgets/settings/ai_training_consent_card.dart';

/// Privacy switches, export and deletion have no backend yet; only the AI
/// training consent is real.
class PrivacyDataScreen extends StatelessWidget {
  const PrivacyDataScreen({super.key});

  static const _toggles = [
    'Share vitals with your therapist',
    'Share journal entries',
    'Share daily mood check-ins',
    'Let Aida use your care plan for context',
    'Anonymous usage analytics',
    'CNIC encrypted at rest',
  ];

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(24, 8, 24, 30),
          children: [
            Row(
              children: [
                IconButton(
                  onPressed: () => Navigator.of(context).maybePop(),
                  icon: const Icon(Icons.chevron_left, color: AppColors.textDark),
                ),
                const Expanded(
                  child: Text(
                    'PRIVACY & DATA',
                    textAlign: TextAlign.center,
                    style: TextStyle(letterSpacing: 1, color: AppColors.textLabel, fontWeight: FontWeight.w600, fontSize: 12),
                  ),
                ),
                const SizedBox(width: 48),
              ],
            ),
            const SizedBox(height: 8),
            Text('What your therapist sees.', style: AppTextStyles.heading(size: 26)),
            const SizedBox(height: 8),
            Text('Sharing controls are not available yet.', style: AppTextStyles.body()),
            const SizedBox(height: 22),
            Material(
              color: Colors.white,
              borderRadius: BorderRadius.circular(20),
              child: Column(
                children: [
                  for (var i = 0; i < _toggles.length; i++) ...[
                    SwitchListTile(
                      title: Text(_toggles[i], style: const TextStyle(fontWeight: FontWeight.w600, color: AppColors.textDark, fontSize: 14)),
                      subtitle: const Text('Not available yet', style: TextStyle(fontSize: 12, color: AppColors.textMuted)),
                      value: false,
                      onChanged: null,
                    ),
                    if (i != _toggles.length - 1) const Divider(height: 1, indent: 16, endIndent: 16, color: AppColors.border),
                  ],
                ],
              ),
            ),
            const SizedBox(height: 22),
            const AiTrainingConsentCard(),
            const SizedBox(height: 22),
            Container(
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(color: AppColors.infoBoxBackground, borderRadius: BorderRadius.circular(18)),
              child: const Row(
                children: [
                  Icon(Icons.shield_outlined, size: 18, color: AppColors.infoBoxText),
                  SizedBox(width: 12),
                  Expanded(
                    child: Text(
                      'Your journal and check-in notes are only visible to you. Your current psychologist can see your moods, your mental health history and your care plan activity.',
                      style: TextStyle(fontSize: 12, color: AppColors.infoBoxText, height: 1.4),
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 22),
            _ActionRow(
              icon: Icons.download_outlined,
              label: 'Export my data',
              onTap: () => showMessage(context, 'Exporting your data is not available yet.'),
            ),
            const SizedBox(height: 10),
            _ActionRow(
              icon: Icons.delete_outline,
              label: 'Delete my account',
              isDestructive: true,
              onTap: () => showMessage(context, 'Deleting your account is not available yet.'),
            ),
          ],
        ),
      ),
    );
  }
}

class _ActionRow extends StatelessWidget {
  const _ActionRow({required this.icon, required this.label, required this.onTap, this.isDestructive = false});
  final IconData icon;
  final String label;
  final VoidCallback onTap;
  final bool isDestructive;

  @override
  Widget build(BuildContext context) {
    final color = isDestructive ? AppColors.sos : AppColors.textDark;
    return GestureDetector(
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: 16),
        decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(18)),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(icon, size: 18, color: color),
            const SizedBox(width: 10),
            Text(label, style: TextStyle(color: color, fontWeight: FontWeight.w700, fontSize: 14)),
          ],
        ),
      ),
    );
  }
}
