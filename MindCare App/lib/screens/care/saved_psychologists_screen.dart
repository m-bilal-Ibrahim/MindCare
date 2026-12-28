import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../main.dart';
import '../../models/therapy_data.dart';
import '../../providers/therapy_provider.dart';
import '../../widgets/care/therapist_card.dart';
import '../../widgets/common/async_view.dart';
import '../../widgets/common/page_skeletons.dart';
import '../../widgets/common/primary_button.dart';
import 'browse_therapists_screen.dart';
import 'plan_trial_screen.dart';

/// The psychologists the patient bookmarked, with today's fee and
/// availability. A card opens the page to request care or book.
class SavedPsychologistsScreen extends StatelessWidget {
  const SavedPsychologistsScreen({super.key});

  static const _title = 'SAVED PSYCHOLOGISTS';

  void _open(BuildContext context, Widget screen) => Navigator.of(context).push(MaterialPageRoute(builder: (_) => MobileFrame(child: screen)));

  @override
  Widget build(BuildContext context) {
    return AsyncView<List<Therapist>>(
      page: true,
      title: _title,
      skeleton: const TherapistListSkeleton(),
      load: () => context.read<TherapyProvider>().fetchSaved(),
      builder: (context, loaded, _) {
        final therapy = context.watch<TherapyProvider>();
        final saved = loaded.where((t) => therapy.isBookmarked(t.id)).toList();
        // Saved, but the directory no longer lists them.
        final gone = therapy.bookmarkedTherapistIds.difference({for (final t in loaded) t.id}).length;
        return AsyncPage(
          title: _title,
          children: [
            if (saved.isEmpty && gone == 0) ...[
              const SizedBox(height: 32),
              const Icon(Icons.bookmark_border, size: 40, color: AppColors.textMuted),
              const SizedBox(height: 14),
              Text('No one saved yet', textAlign: TextAlign.center, style: AppTextStyles.heading(size: 22)),
              const SizedBox(height: 8),
              Text('Tap the bookmark on a psychologist to find them here when you need them.', textAlign: TextAlign.center, style: AppTextStyles.body()),
              const SizedBox(height: 24),
              PrimaryButton(label: 'Find a psychologist', onPressed: () => _open(context, const BrowseTherapistsScreen())),
            ],
            for (final t in saved)
              TherapistCard(
                therapist: t,
                onViewPlan: () {
                  therapy.selectTherapist(t);
                  _open(context, const PlanTrialScreen());
                },
              ),
            if (gone > 0)
              Text(
                '$gone saved ${gone == 1 ? 'psychologist is' : 'psychologists are'} not listed on MindCare right now.',
                textAlign: TextAlign.center,
                style: AppTextStyles.body(size: 13),
              ),
          ],
        );
      },
    );
  }
}
