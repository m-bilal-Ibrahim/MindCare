import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../core/services/api_client.dart';
import '../../core/services/share_service.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/app_feedback.dart';
import '../../main.dart';
import '../../providers/therapy_provider.dart';
import '../../widgets/care/benefit_row.dart';
import '../../widgets/care/plan_option_tile.dart';
import '../../widgets/care/therapist_card.dart';
import '../../widgets/common/primary_button.dart';
import '../../widgets/common/sos_button.dart';
import '../profile/personal_details_screen.dart';
import 'schedule_screen.dart';

class PlanTrialScreen extends StatelessWidget {
  const PlanTrialScreen({super.key});

  Future<void> _primary(BuildContext context, int id) async {
    final therapy = context.read<TherapyProvider>();
    final navigator = Navigator.of(context);
    if (therapy.current?.id == id) {
      navigator.push(MaterialPageRoute(builder: (_) => const MobileFrame(child: ScheduleScreen())));
      return;
    }
    try {
      await therapy.requestCare(id);
      if (context.mounted) showMessage(context, 'Request sent. You will be notified when they answer.');
    } on ApiException catch (e) {
      if (!context.mounted) return;
      showMessage(context, e.fieldErrors.values.firstOrNull ?? e.message);
      if (e.fieldErrors.containsKey('date_of_birth')) {
        navigator.push(MaterialPageRoute(builder: (_) => const MobileFrame(child: PersonalDetailsScreen())));
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final provider = context.watch<TherapyProvider>();
    final therapist = provider.selectedTherapist;

    if (therapist == null) {
      return const Scaffold(body: Center(child: Text('No therapist selected')));
    }

    final bookmarked = provider.isBookmarked(therapist.id);
    final isMine = provider.current?.id == therapist.id;
    final isPending = (provider.pendingCare?['psychologist'] as Map<String, dynamic>?)?['id'] == therapist.id;
    final subtitle = [therapist.specialty, therapist.qualifications].where((s) => s.isNotEmpty).join(' · ');

    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: Stack(
          children: [
            ListView(
              padding: const EdgeInsets.fromLTRB(24, 8, 24, 130),
              children: [
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    IconButton(
                      onPressed: () => Navigator.of(context).maybePop(),
                      icon: const Icon(Icons.chevron_left, color: AppColors.textDark),
                    ),
                    Row(
                      children: [
                        _CircleIconButton(
                          icon: bookmarked ? Icons.bookmark : Icons.bookmark_border,
                          iconColor: bookmarked ? AppColors.progressActive : AppColors.textDark,
                          onTap: () {
                            context.read<TherapyProvider>().toggleBookmark(therapist.id);
                            showMessage(context, bookmarked ? 'Removed from saved' : 'Saved for later');
                          },
                        ),
                        const SizedBox(width: 10),
                        _CircleIconButton(
                          icon: Icons.ios_share,
                          onTap: () => ShareService.instance.shareText(
                            '${therapist.name} on MindCare. ${therapist.feeText} per session.',
                            subject: 'Check out this therapist on MindCare',
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
                const SizedBox(height: 6),
                Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    TherapistAvatar(therapist: therapist, radius: 32),
                    const SizedBox(width: 16),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(therapist.name, style: AppTextStyles.heading(size: 22)),
                          const SizedBox(height: 4),
                          Text(subtitle, style: AppTextStyles.body(size: 13)),
                          const SizedBox(height: 6),
                          Text('Ratings and reviews not available yet', style: AppTextStyles.body(size: 13)),
                        ],
                      ),
                    ),
                  ],
                ),
                if (therapist.bio.isNotEmpty) ...[
                  const SizedBox(height: 16),
                  Text(therapist.bio, style: AppTextStyles.body(size: 13)),
                ],
                const SizedBox(height: 20),
                Container(
                  padding: const EdgeInsets.all(16),
                  decoration: BoxDecoration(
                    gradient: const LinearGradient(colors: [Color(0xFFF0DEB9), Color(0xFFE1E6DC)]),
                    borderRadius: BorderRadius.circular(20),
                  ),
                  child: Row(
                    children: [
                      Container(
                        width: 40,
                        height: 40,
                        decoration: BoxDecoration(color: AppColors.amberSegment, borderRadius: BorderRadius.circular(12)),
                        child: const Icon(Icons.eco_outlined, color: Colors.white, size: 18),
                      ),
                      const SizedBox(width: 14),
                      Expanded(child: Text('Free trial: not available yet.', style: AppTextStyles.body(size: 13, color: AppColors.textDark))),
                    ],
                  ),
                ),
                const SizedBox(height: 24),
                Text('CHOOSE YOUR PLAN', style: AppTextStyles.label()),
                const SizedBox(height: 12),
                PlanOptionTile(
                  selected: true,
                  title: 'Per session',
                  subtitle: therapist.sessionMinutes == null ? 'One video session' : 'One ${therapist.sessionMinutes}-minute video session',
                  price: therapist.feeText,
                  priceUnit: '/ session',
                  onTap: () {},
                ),
                for (final plan in const ['Monthly', 'Yearly'])
                  PlanOptionTile(
                    selected: false,
                    title: plan,
                    subtitle: 'Not available yet',
                    price: '—',
                    priceUnit: '',
                    onTap: () => showMessage(context, '$plan plans are not available yet.'),
                  ),
                const SizedBox(height: 20),
                Text('WHAT YOU GET', style: AppTextStyles.label()),
                const SizedBox(height: 12),
                Container(
                  decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(18)),
                  child: const Column(
                    children: [
                      BenefitRow(icon: Icons.videocam_outlined, title: 'Video sessions', subtitle: 'At times your psychologist offers.'),
                      BenefitRow(icon: Icons.chat_bubble_outline, title: 'In-between chat', subtitle: 'Message them once they accept you.'),
                      BenefitRow(icon: Icons.auto_awesome, title: 'Your care plan', subtitle: 'Updated by your psychologist.', showDivider: false),
                    ],
                  ),
                ),
              ],
            ),
            Positioned(
              left: 24,
              right: 24,
              bottom: 16,
              child: Row(
                children: [
                  Expanded(
                    child: PrimaryButton(
                      label: isMine
                          ? 'Book a session'
                          : isPending
                              ? 'Request sent'
                              : therapist.accepting
                                  ? 'Request care'
                                  : 'Not taking patients',
                      onPressed: isMine || (!isPending && therapist.accepting) ? () => _primary(context, therapist.id) : null,
                    ),
                  ),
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

class _CircleIconButton extends StatelessWidget {
  const _CircleIconButton({required this.icon, required this.onTap, this.iconColor});
  final IconData icon;
  final VoidCallback onTap;
  final Color? iconColor;

  @override
  Widget build(BuildContext context) {
    return Material(
      color: Colors.white,
      shape: const CircleBorder(),
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onTap,
        child: SizedBox(width: 42, height: 42, child: Icon(icon, size: 18, color: iconColor ?? AppColors.textDark)),
      ),
    );
  }
}
