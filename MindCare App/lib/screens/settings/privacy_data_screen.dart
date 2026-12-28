import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/app_feedback.dart';
import '../../core/services/api_client.dart';
import '../../core/services/share_service.dart';
import '../../core/utils/date_labels.dart';
import '../../providers/profile_provider.dart';
import '../../widgets/settings/ai_training_consent_card.dart';

/// The privacy switches have no backend yet. Export, account deletion and the
/// AI training consent are real.
class PrivacyDataScreen extends StatelessWidget {
  const PrivacyDataScreen({super.key});

  static Future<String?> _askPassword(BuildContext context, {required String title, required String message, required String action}) {
    var password = '';
    return showDialog<String>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        backgroundColor: AppColors.background,
        title: Text(title, style: const TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark)),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(message, style: AppTextStyles.body(size: 14)),
            const SizedBox(height: 12),
            TextField(obscureText: true, decoration: const InputDecoration(labelText: 'Your password'), onChanged: (v) => password = v),
          ],
        ),
        actions: [
          TextButton(onPressed: () => Navigator.of(dialogContext).pop(), child: const Text('Cancel', style: TextStyle(color: AppColors.textMuted))),
          TextButton(onPressed: () => Navigator.of(dialogContext).pop(password), child: Text(action, style: const TextStyle(color: AppColors.textDark, fontWeight: FontWeight.w700))),
        ],
      ),
    );
  }

  Future<void> _export(BuildContext context) async {
    final password = await _askPassword(context, title: 'Export my data', message: 'Enter your password to download a copy of your data.', action: 'Export');
    if (password == null || password.isEmpty || !context.mounted) return;
    showMessage(context, 'Preparing your data…');
    await runAction(context, () async {
      final data = await ApiClient.instance.post('/patients/me/export/', {'password': password});
      await ShareService.instance.shareJson(data, 'mindcare-data.json');
    }, success: 'Your data is ready.');
  }

  Future<void> _deleteAccount(BuildContext context) async {
    const path = '/patients/me/deletion-request/';
    Map<String, dynamic>? request;
    final loaded = await runAction(context, () async {
      request = (await ApiClient.instance.get(path) as Map<String, dynamic>)['request'] as Map<String, dynamic>?;
    });
    if (!loaded || !context.mounted) return;

    if (request?['status'] == 'open') {
      final withdraw = await showDialog<bool>(
        context: context,
        builder: (dialogContext) => AlertDialog(
          backgroundColor: AppColors.background,
          title: const Text('Deletion requested', style: TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark)),
          content: Text('You asked us to delete your account on ${DateLabels.long(DateTime.parse(request!['created_at'] as String).toLocal())}.', style: AppTextStyles.body(size: 14)),
          actions: [
            TextButton(onPressed: () => Navigator.of(dialogContext).pop(false), child: const Text('Close', style: TextStyle(color: AppColors.textMuted))),
            TextButton(onPressed: () => Navigator.of(dialogContext).pop(true), child: const Text('Withdraw request', style: TextStyle(color: AppColors.textDark, fontWeight: FontWeight.w700))),
          ],
        ),
      );
      if (withdraw == true && context.mounted) {
        await runAction(context, () => ApiClient.instance.delete(path), success: 'Deletion request withdrawn.');
      }
      return;
    }

    final password = await _askPassword(context,
        title: 'Delete my account', message: 'This asks MindCare to delete your account and data. Enter your password to confirm.', action: 'Request deletion');
    if (password == null || password.isEmpty || !context.mounted) return;
    await runAction(context, () => ApiClient.instance.post(path, {'password': password}), success: 'Deletion requested. You can withdraw it from here.');
  }

  /// The history is only filled in during sign-up; it can always be removed.
  Future<void> _deleteHistory(BuildContext context) async {
    final sure = await showDialog<bool>(
      context: context,
      builder: (d) => AlertDialog(
        backgroundColor: AppColors.background,
        title: const Text('Delete your mental health history?', style: TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark)),
        content: Text("The answers you gave at sign-up are removed from MindCare. This can't be undone, and they can't be added again in the app.", style: AppTextStyles.body(size: 14)),
        actions: [
          TextButton(onPressed: () => Navigator.pop(d, false), child: const Text('Keep it', style: TextStyle(color: AppColors.textMuted))),
          TextButton(onPressed: () => Navigator.pop(d, true), child: const Text('Delete', style: TextStyle(color: AppColors.sos, fontWeight: FontWeight.w700))),
        ],
      ),
    );
    if (sure != true || !context.mounted) return;
    final error = await context.read<ProfileProvider>().deleteHistory();
    if (context.mounted) showMessage(context, error?.message ?? 'Your history was deleted.');
  }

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
              onTap: () => _export(context),
            ),
            const SizedBox(height: 10),
            _ActionRow(
              icon: Icons.history_edu_outlined,
              label: 'Delete my mental health history',
              isDestructive: true,
              onTap: () => _deleteHistory(context),
            ),
            const SizedBox(height: 10),
            _ActionRow(
              icon: Icons.delete_outline,
              label: 'Delete my account',
              isDestructive: true,
              onTap: () => _deleteAccount(context),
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
