import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../widgets/motion/motion.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/date_labels.dart';
import '../../providers/checkin_provider.dart';
import '../../providers/journal_provider.dart';
import '../../core/utils/app_feedback.dart';
import '../../widgets/premium/premium_widgets.dart';

class JournalEntryScreen extends StatelessWidget {
  const JournalEntryScreen({super.key, required this.entryId});
  final String entryId;

  Future<void> _confirmDelete(BuildContext context) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        backgroundColor: AppColors.background,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
        title: const Text('Delete this entry?', style: TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark)),
        content: Text("It can't be recovered afterwards.", style: AppTextStyles.body(size: 14)),
        actions: [
          TextButton(onPressed: () => Navigator.of(dialogContext).pop(false), child: const Text('Cancel', style: TextStyle(color: AppColors.textMuted))),
          TextButton(onPressed: () => Navigator.of(dialogContext).pop(true), child: const Text('Delete', style: TextStyle(color: AppColors.sos, fontWeight: FontWeight.w700))),
        ],
      ),
    );
    if (confirmed == true && context.mounted) {
      final navigator = Navigator.of(context);
      final journal = context.read<JournalProvider>();
      if (await runAction(context, () => journal.deleteEntry(entryId), success: 'Entry deleted.')) navigator.pop();
    }
  }

  Future<void> _confirmShare(BuildContext context, bool share) async {
    final sure = await showDialog<bool>(
      context: context,
      builder: (dialog) => AlertDialog(
        backgroundColor: AppColors.background,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
        title: Text(share ? 'Share this entry?' : 'Stop sharing?', style: const TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark)),
        content: Text(
          share
              ? 'Your current psychologist will be able to read this entry. You can stop sharing at any time.'
              : 'Your psychologist will no longer be able to open this entry.',
          style: AppTextStyles.body(size: 14),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(dialog, false), child: const Text('Cancel', style: TextStyle(color: AppColors.textMuted))),
          TextButton(
            onPressed: () => Navigator.pop(dialog, true),
            child: Text(share ? 'Share' : 'Stop sharing', style: const TextStyle(color: AppColors.textDark, fontWeight: FontWeight.w700)),
          ),
        ],
      ),
    );
    if (sure != true || !context.mounted) return;
    final journal = context.read<JournalProvider>();
    await runAction(context, () => journal.setShared(entryId, share), success: share ? 'Shared with your psychologist.' : 'No longer shared.');
  }

  @override
  Widget build(BuildContext context) {
    final entry = context.watch<JournalProvider>().byId(entryId);
    if (entry == null) {
      return const Scaffold(backgroundColor: AppColors.background, body: SizedBox.shrink());
    }

    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(24, 8, 24, 32),
          children: cascade([
            PremiumTopBar(
              label: 'JOURNAL',
              trailing: IconButton(
                tooltip: 'Delete entry',
                onPressed: () => _confirmDelete(context),
                icon: const Icon(Icons.delete_outline, color: AppColors.textMuted, size: 20),
              ),
            ),
            const SizedBox(height: 10),
            Text(
              '${DateLabels.long(entry.createdAt)} · ${DateLabels.time(entry.createdAt)}'.toUpperCase(),
              style: AppTextStyles.label(),
            ),
            if (entry.mood != null) ...[
              const SizedBox(height: 10),
              Row(
                children: [
                  Container(width: 12, height: 12, decoration: BoxDecoration(color: CheckinProvider.moodFor(entry.mood!).color, shape: BoxShape.circle)),
                  const SizedBox(width: 8),
                  Text('Feeling ${CheckinProvider.moodFor(entry.mood!).label.toLowerCase()}', style: AppTextStyles.body(size: 13)),
                ],
              ),
            ],
            const SizedBox(height: 14),
            if (entry.title != null) ...[
              Text(entry.title!, style: AppTextStyles.heading(size: 26)),
              const SizedBox(height: 14),
            ],
            Container(
              padding: const EdgeInsets.all(20),
              decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(20)),
              child: SelectableText(entry.body, style: AppTextStyles.body(size: 15, color: AppColors.textDark).copyWith(height: 1.6)),
            ),
            const SizedBox(height: 14),
            Material(
              color: AppColors.cardBackground,
              borderRadius: const BorderRadius.all(Radius.circular(18)),
              clipBehavior: Clip.antiAlias,
              child: SwitchListTile(
                secondary: Icon(entry.sharedAt == null ? Icons.lock_outline : Icons.visibility_outlined, size: 18, color: AppColors.textDark),
                title: Text(
                  entry.sharedAt == null ? 'Share with my psychologist' : 'Shared with your psychologist',
                  style: const TextStyle(fontWeight: FontWeight.w600, color: AppColors.textDark),
                ),
                subtitle: Text(entry.sharedAt == null ? 'Private to you.' : 'Since ${DateLabels.long(entry.sharedAt!)}. Turn off to stop sharing.'),
                value: entry.sharedAt != null,
                activeTrackColor: AppColors.progressActive,
                onChanged: (on) => _confirmShare(context, on),
              ),
            ),
            const SizedBox(height: 10),
            Text(
              'Your psychologist reads only the entries you share, and nobody is alerted by what you write. If you are in danger, press SOS.',
              style: AppTextStyles.body(size: 12),
            ),
          ]),
        ),
      ),
    );
  }
}
