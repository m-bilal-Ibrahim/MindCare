import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../models/community_data.dart';
import '../motion/motion.dart';

enum CreatorStep { apply, startCircle, makePublic }

/// The way to become a community creator, on Circles: apply, wait for the
/// admin, then start circles. Hidden while the patient is banned.
class CreatorCard extends StatelessWidget {
  const CreatorCard({super.key, required this.me, required this.onOpen});
  final CommunityMe me;
  final ValueChanged<CreatorStep> onOpen;

  @override
  Widget build(BuildContext context) {
    final running = 'You run ${me.openCommunities} of ${me.maxOpenCommunities} open circles.';
    final (IconData icon, String title, String body, CreatorStep? step) = switch (me.application?.status) {
      'approved' when me.canCreate => (Icons.add_circle_outline, 'Start a circle', "You're a creator. $running", CreatorStep.startCircle),
      'approved' when !me.isProfilePublic => (Icons.visibility_outlined, 'Make your profile public', 'Creators show their real name, so a private profile can\'t start a circle.', CreatorStep.makePublic),
      'approved' => (Icons.verified_outlined, "You're a creator", '$running Close one to start another.', null),
      'pending' => (Icons.hourglass_top, 'Waiting for review', 'An admin is reading your creator application.', CreatorStep.apply),
      'rejected' || 'revoked' when me.canApply => (Icons.refresh, 'Apply again', 'You can send a new creator application now.', CreatorStep.apply),
      'rejected' => (Icons.info_outline, 'Not approved this time', 'See the reason and when you can apply again.', CreatorStep.apply),
      'revoked' => (Icons.info_outline, 'Creator approval removed', 'See the reason and when you can apply again.', CreatorStep.apply),
      _ => (Icons.groups_outlined, 'Become a creator', 'Run your own circle and plan meet-ups. An admin reads every application.', CreatorStep.apply),
    };

    return PressScale(
      onTap: step == null ? null : () => onOpen(step),
      child: Container(
        width: double.infinity,
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(color: AppColors.infoBoxBackground, borderRadius: BorderRadius.circular(20)),
        child: Row(
          children: [
            Container(
              width: 44,
              height: 44,
              decoration: BoxDecoration(color: AppColors.primaryDark, borderRadius: BorderRadius.circular(14)),
              child: Icon(icon, color: Colors.white, size: 22),
            ),
            const SizedBox(width: 14),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(title, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15, color: AppColors.textDark)),
                  const SizedBox(height: 3),
                  Text(body, style: AppTextStyles.body(size: 12, color: AppColors.infoBoxText)),
                ],
              ),
            ),
            if (step != null) const Icon(Icons.chevron_right, color: AppColors.infoBoxText),
          ],
        ),
      ),
    );
  }
}
