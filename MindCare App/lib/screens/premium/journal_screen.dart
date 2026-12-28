import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/date_labels.dart';
import '../../main.dart';
import '../../models/premium_data.dart';
import '../../providers/checkin_provider.dart';
import '../../providers/journal_provider.dart';
import '../../widgets/common/async_view.dart';
import '../../widgets/common/page_skeletons.dart';
import '../../widgets/common/load_more.dart';
import '../../widgets/premium/premium_widgets.dart';
import '../../widgets/common/primary_button.dart';
import '../../widgets/common/sos_button.dart';
import 'journal_editor_screen.dart';
import 'journal_entry_screen.dart';

class JournalScreen extends StatefulWidget {
  const JournalScreen({super.key});

  @override
  State<JournalScreen> createState() => _JournalScreenState();
}

class _JournalScreenState extends State<JournalScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) context.read<JournalProvider>().load();
    });
  }

  @override
  Widget build(BuildContext context) => _JournalBody(
        onWrite: () => Navigator.of(context).push(
          MaterialPageRoute(builder: (_) => const MobileFrame(child: JournalEditorScreen())),
        ),
      );
}

class _JournalBody extends StatelessWidget {
  const _JournalBody({required this.onWrite});
  final VoidCallback onWrite;

  @override
  Widget build(BuildContext context) => LoadMore(onLoadMore: () => context.read<JournalProvider>().loadMore(), child: _page(context));

  Widget _page(BuildContext context) {
    final journal = context.watch<JournalProvider>();
    final entries = journal.entries;

    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: Stack(
          children: [
            ListView(
              padding: const EdgeInsets.fromLTRB(24, 8, 24, 130),
              children: [
                const PremiumTopBar(label: 'JOURNAL'),
                const SizedBox(height: 10),
                Text.rich(
                  TextSpan(
                    style: AppTextStyles.heading(size: 30),
                    children: [
                      const TextSpan(text: 'Write it\n'),
                      TextSpan(text: 'down.', style: AppTextStyles.heading(size: 30, style: FontStyle.italic)),
                    ],
                  ),
                ),
                const SizedBox(height: 8),
                Text('Only you can read your journal.', style: AppTextStyles.body()),
                const SizedBox(height: 20),
                _PromptCard(onTap: onWrite),
                const SizedBox(height: 24),
                if (!journal.loaded)
                  journal.error == null
                      ? const Column(children: [ListSkeleton(count: 3, leading: 0), SlowServerNote()])
                      : MessageView(text: journal.error!, icon: Icons.cloud_off_outlined, actionLabel: 'Try again', onAction: journal.load)
                else if (entries.isEmpty)
                  const _EmptyJournal()
                else ...[
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Text('YOUR ENTRIES', style: AppTextStyles.label()),
                      Flexible(
                        child: Text(
                          '${entries.length} ${entries.length == 1 ? 'entry' : 'entries'} · sharing not available yet',
                          textAlign: TextAlign.end,
                          style: AppTextStyles.body(size: 12),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 12),
                  for (final entry in entries) _EntryTile(entry: entry),
                ],
              ],
            ),
            Positioned(
              left: 24,
              right: 24,
              bottom: 16,
              child: Row(
                children: [
                  Expanded(child: PrimaryButton(label: 'New entry', icon: Icons.edit_outlined, onPressed: onWrite)),
                  const SizedBox(width: 12),
                  const SosButton(),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _PromptCard extends StatelessWidget {
  const _PromptCard({required this.onTap});
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.all(18),
        decoration: BoxDecoration(color: AppColors.infoBoxBackground, borderRadius: BorderRadius.circular(20)),
        child: Row(
          children: [
            Container(
              width: 40,
              height: 40,
              decoration: const BoxDecoration(color: AppColors.primaryDark, shape: BoxShape.circle),
              child: const Icon(Icons.auto_awesome, color: Colors.white, size: 18),
            ),
            const SizedBox(width: 14),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text("TODAY'S PROMPT", style: AppTextStyles.label().copyWith(color: AppColors.infoBoxText)),
                  const SizedBox(height: 4),
                  Text('What took up most of your mind today?', style: AppTextStyles.heading(size: 17)),
                ],
              ),
            ),
            const Icon(Icons.chevron_right, color: AppColors.infoBoxText),
          ],
        ),
      ),
    );
  }
}

class _EmptyJournal extends StatelessWidget {
  const _EmptyJournal();

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(vertical: 32, horizontal: 24),
      decoration: BoxDecoration(color: AppColors.cardBackground, borderRadius: BorderRadius.circular(22)),
      child: Column(
        children: [
          Container(
            width: 56,
            height: 56,
            decoration: const BoxDecoration(color: AppColors.chipUnselected, shape: BoxShape.circle),
            child: const Icon(Icons.edit_note, size: 28, color: AppColors.primaryDark),
          ),
          const SizedBox(height: 14),
          Text('No entries yet', style: AppTextStyles.heading(size: 20)),
          const SizedBox(height: 6),
          Text(
            'A few lines is enough. Your first entry will appear here.',
            textAlign: TextAlign.center,
            style: AppTextStyles.body(size: 13),
          ),
        ],
      ),
    );
  }
}

class _EntryTile extends StatelessWidget {
  const _EntryTile({required this.entry});
  final JournalEntry entry;

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: () => Navigator.of(context).push(
        MaterialPageRoute(builder: (_) => MobileFrame(child: JournalEntryScreen(entryId: entry.id))),
      ),
      child: Container(
        margin: const EdgeInsets.only(bottom: 12),
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(18)),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // Grey when the entry has no mood.
            Container(
              width: 12,
              height: 12,
              margin: const EdgeInsets.only(top: 4),
              decoration: BoxDecoration(color: entry.mood == null ? AppColors.border : CheckinProvider.moodFor(entry.mood!).color, shape: BoxShape.circle),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Text(
                        '${DateLabels.day(entry.createdAt)} · ${DateLabels.time(entry.createdAt)}',
                        style: AppTextStyles.label().copyWith(fontSize: 11),
                      ),
                      const Spacer(),
                    ],
                  ),
                  const SizedBox(height: 6),
                  if (entry.title != null) ...[
                    Text(entry.title!, style: const TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark, fontSize: 15)),
                    const SizedBox(height: 3),
                  ],
                  Text(
                    entry.body,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: AppTextStyles.body(size: 13),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
