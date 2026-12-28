import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../widgets/motion/motion.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/app_feedback.dart';
import '../../core/services/api_client.dart';
import '../../core/services/share_service.dart';
import '../../core/utils/date_labels.dart';
import '../../providers/profile_provider.dart';
import '../../widgets/motion/page_band.dart';
import '../../widgets/profile/profile_widgets.dart' show ProfileTopBar;
import '../../widgets/settings/ai_training_consent_card.dart';

/// Who can read what, the AI training consent, and the patient's own data:
/// export, delete the history, ask for the account to be deleted.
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
            const PageBand(
              title: 'Your data, your choice.',
              subtitle: 'See who can read what, and take it with you.',
              colors: BandColors.care,
              icons: [Icons.lock_outline, Icons.shield_outlined, Icons.key_outlined],
            ),
            const SizedBox(height: 24),
            Text('YOUR PSYCHOLOGIST CAN SEE', style: AppTextStyles.label()),
            const SizedBox(height: 12),
            const _AccessCard(
              color: AppColors.progressActive,
              badge: Icons.visibility_outlined,
              badgeLabel: 'Shared',
              rows: [
                (Icons.mood, 'Your moods', 'The daily check-in, without your notes'),
                (Icons.history_edu_outlined, 'Mental health history', 'What you answered at sign-up'),
                (Icons.task_alt, 'Care plan activity', 'Tasks you tick, with their notes'),
              ],
            ),
            const SizedBox(height: 8),
            Text('Only while you are in care with them. It stops when care ends.', style: AppTextStyles.body(size: 12)),
            const SizedBox(height: 24),
            Text('ONLY YOU CAN SEE', style: AppTextStyles.label()),
            const SizedBox(height: 12),
            const _AccessCard(
              color: AppColors.programThinking,
              badge: Icons.lock_outline,
              badgeLabel: 'Private',
              rows: [
                (Icons.auto_stories_outlined, 'Your journal', 'Every entry, title and mood in it'),
                (Icons.sticky_note_2_outlined, 'Check-in notes', 'What you write next to a mood'),
              ],
            ),
            const SizedBox(height: 24),
            Text('AI', style: AppTextStyles.label()),
            const SizedBox(height: 12),
            const AiTrainingConsentCard(),
            const SizedBox(height: 24),
            Text('YOUR DATA', style: AppTextStyles.label()),
            const SizedBox(height: 12),
            _ActionRow(
              icon: Icons.download_outlined,
              label: 'Export my data',
              about: 'Get a copy of everything as a file',
              onTap: () => _export(context),
            ),
            const SizedBox(height: 10),
            _ActionRow(
              icon: Icons.history_edu_outlined,
              label: 'Delete my mental health history',
              about: 'Removes your sign-up answers for good',
              isDestructive: true,
              onTap: () => _deleteHistory(context),
            ),
            const SizedBox(height: 10),
            _ActionRow(
              icon: Icons.delete_outline,
              label: 'Delete my account',
              about: 'Sends a request. You can withdraw it here',
              isDestructive: true,
              onTap: () => _deleteAccount(context),
            ),
          ]),
        ),
      ),
    );
  }
}

/// Kinds of data that share the same audience, each with the same badge.
class _AccessCard extends StatelessWidget {
  const _AccessCard({required this.color, required this.badge, required this.badgeLabel, required this.rows});
  final Color color;
  final IconData badge;
  final String badgeLabel;
  final List<(IconData, String, String)> rows;

  @override
  Widget build(BuildContext context) => PressScale(
        tint: color,
        child: Container(
          padding: const EdgeInsets.symmetric(vertical: 6),
          decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(20)),
          child: Column(
            children: [
              for (final (i, (icon, title, about)) in rows.indexed) ...[
                if (i > 0) const Divider(height: 1, indent: 70, endIndent: 16, color: AppColors.border),
                Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                  child: Row(
                    children: [
                      FloatBob(
                        distance: 2,
                        delay: Duration(milliseconds: 300 * i),
                        child: Container(
                          width: 40,
                          height: 40,
                          decoration: BoxDecoration(color: color.withValues(alpha: 0.13), shape: BoxShape.circle),
                          child: Icon(icon, size: 20, color: color),
                        ),
                      ),
                      const SizedBox(width: 14),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(title, style: const TextStyle(fontWeight: FontWeight.w600, color: AppColors.textDark, fontSize: 14)),
                            const SizedBox(height: 2),
                            Text(about, style: AppTextStyles.body(size: 12)),
                          ],
                        ),
                      ),
                      const SizedBox(width: 8),
                      Icon(badge, size: 18, color: color, semanticLabel: badgeLabel),
                    ],
                  ),
                ),
              ],
            ],
          ),
        ),
      );
}

class _ActionRow extends StatelessWidget {
  const _ActionRow({required this.icon, required this.label, required this.about, required this.onTap, this.isDestructive = false});
  final IconData icon;
  final String label;
  final String about;
  final VoidCallback onTap;
  final bool isDestructive;

  @override
  Widget build(BuildContext context) {
    final color = isDestructive ? AppColors.sos : AppColors.progressActive;
    return Semantics(
      button: true,
      child: PressScale(
        onTap: onTap,
        tint: color,
        child: Container(
          padding: const EdgeInsets.all(14),
          decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(20)),
          child: Row(
            children: [
              Container(
                width: 40,
                height: 40,
                decoration: BoxDecoration(color: color.withValues(alpha: 0.13), shape: BoxShape.circle),
                child: Icon(icon, size: 20, color: color),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(label, style: TextStyle(color: isDestructive ? AppColors.sos : AppColors.textDark, fontWeight: FontWeight.w700, fontSize: 14)),
                    const SizedBox(height: 2),
                    Text(about, style: AppTextStyles.body(size: 12)),
                  ],
                ),
              ),
              const Icon(Icons.chevron_right, color: AppColors.textMuted),
            ],
          ),
        ),
      ),
    );
  }
}
