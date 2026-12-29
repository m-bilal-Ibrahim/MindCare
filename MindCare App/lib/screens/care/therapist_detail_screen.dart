import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../core/constants/features.dart';
import '../../widgets/care/report_psychologist_sheet.dart';
import '../../widgets/motion/motion.dart';
import '../../core/services/api_client.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/app_feedback.dart';
import '../../core/utils/date_labels.dart';
import '../../main.dart';
import '../../models/therapy_data.dart';
import '../../providers/therapy_provider.dart';
import '../../widgets/care/therapist_card.dart';
import '../../widgets/common/async_view.dart';
import '../../widgets/common/page_skeletons.dart';
import '../../widgets/common/primary_button.dart';
import '../messaging/conversation_screen.dart';
import '../messaging/enquiry_screen.dart';
import '../profile/personal_details_screen.dart';
import 'browse_therapists_screen.dart';
import 'past_sessions_screen.dart';
import 'reschedule_screen.dart';
import 'schedule_screen.dart';

/// The patient's psychologist, or (with [psychologistId]) one from the directory.
class TherapistDetailScreen extends StatefulWidget {
  const TherapistDetailScreen({super.key, this.psychologistId});
  final int? psychologistId;

  @override
  State<TherapistDetailScreen> createState() => _TherapistDetailScreenState();
}

class _TherapistDetailScreenState extends State<TherapistDetailScreen> {
  bool _busy = false;

  /// Only a psychologist with a public profile takes enquiries.
  bool _public = false;

  Future<Therapist?> _load() async {
    final therapy = context.read<TherapyProvider>();
    await therapy.loadBookmarks();
    await therapy.loadCare();
    await Future.wait([therapy.load(), therapy.refreshConversations()]);
    final id = widget.psychologistId;
    if (id == null || id == therapy.current?.id) return therapy.current;
    _public = await therapy.hasPublicProfile(id);
    if (_public) await runQuietly(therapy.loadEnquiries);
    return therapy.fetchTherapist(id);
  }

  void _push(Widget screen) => Navigator.of(context).push(MaterialPageRoute(builder: (_) => MobileFrame(child: screen)));

  Future<void> _run(Future<void> Function() call, String success) async {
    setState(() => _busy = true);
    await runAction(context, call, success: success);
    if (mounted) setState(() => _busy = false);
  }

  Future<void> _request(int id) async {
    setState(() => _busy = true);
    try {
      await context.read<TherapyProvider>().requestCare(id);
      if (mounted) showMessage(context, "Request sent. You'll get a notification when they answer.");
    } on ApiException catch (e) {
      if (!mounted) return;
      showMessage(context, e.fieldErrors.values.firstOrNull ?? e.message);
      // The backend asks for a date of birth before the first request.
      if (e.fieldErrors.containsKey('date_of_birth')) _push(const PersonalDetailsScreen());
    }
    if (mounted) setState(() => _busy = false);
  }

  Future<void> _end() async {
    final sure = await showDialog<bool>(
      context: context,
      builder: (dialog) => AlertDialog(
        title: const Text('End care?'),
        content: const Text('Your upcoming sessions will be cancelled and you will no longer be able to message this psychologist.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(dialog, false), child: const Text('Keep')),
          TextButton(onPressed: () => Navigator.pop(dialog, true), child: const Text('End care', style: TextStyle(color: AppColors.sos))),
        ],
      ),
    );
    if (sure == true && mounted) await _run(context.read<TherapyProvider>().endCare, 'Care ended.');
  }

  @override
  Widget build(BuildContext context) {
    return AsyncView<Therapist?>(
      page: true,
      title: widget.psychologistId == null ? 'YOUR THERAPIST' : 'THERAPIST',
      skeleton: const TherapistDetailSkeleton(),
      load: _load,
      builder: (context, loaded, _) => _buildBody(context, loaded),
    );
  }

  Widget _buildBody(BuildContext context, Therapist? loaded) {
    final therapy = context.watch<TherapyProvider>();
    // Follows care changes: after "End care" the current psychologist is gone.
    final therapist = widget.psychologistId == null ? therapy.current : loaded;
    if (therapist == null) return const _NoTherapist();

    final mine = therapy.current?.id == therapist.id;
    final pendingHere = (therapy.pendingCare?['psychologist'] as Map<String, dynamic>?)?['id'] == therapist.id;
    final since = therapy.currentSince;
    final chat = therapy.conversationWith(therapist.id);
    // A declined one can be sent again later, so it doesn't count.
    final asked = therapy.enquiryWith(therapist.id);
    final enquiry = asked?['status'] == 'open' ? asked : null;
    final sessionsWithYou = therapy.sessions
        .where((s) => s['status'] == 'completed' && (s['psychologist'] as Map<String, dynamic>)['id'] == therapist.id)
        .length;
    final specialties = therapist.specialty.isEmpty ? const <String>[] : therapist.specialty.split(', ');

    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(24, 8, 24, 30),
          children: cascade([
            _Header(title: mine ? 'YOUR THERAPIST' : 'THERAPIST', action: SaveTherapistButton(therapist: therapist)),
            const SizedBox(height: 12),
            Center(
              child: Column(
                children: [
                  RippleRings(size: 150, rings: 2, color: AppColors.progressActive, child: TherapistAvatar(therapist: therapist, radius: 42)),
                  Text(therapist.name, style: AppTextStyles.heading(size: 22)),
                  const SizedBox(height: 4),
                  Text(therapist.qualifications, textAlign: TextAlign.center, style: AppTextStyles.body(size: 13)),
                  const SizedBox(height: 4),
                  Text(
                    mine && since != null ? 'With you since ${DateLabels.long(since)}' : '${therapist.feeText} per session',
                    style: AppTextStyles.body(size: 12),
                  ),
                  const SizedBox(height: 10),
                  Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      if (Features.ratings) ...[
                        const Icon(Icons.star_border, size: 16, color: AppColors.textMuted),
                        const SizedBox(width: 4),
                        Text('Ratings not available yet', style: AppTextStyles.body(size: 12)),
                      ],
                      if (mine) ...[
                        if (Features.ratings) const SizedBox(width: 12),
                        Text('$sessionsWithYou sessions with you', style: AppTextStyles.body(size: 12)),
                      ],
                    ],
                  ),
                ],
              ),
            ),
            const SizedBox(height: 24),
            if (mine) ...[
              Row(
                children: [
                  Expanded(
                    child: _OutlineAction(
                      icon: Icons.chat_bubble_outline,
                      label: 'Message',
                      onPressed: () => chat == null ? showMessage(context, "This chat couldn't be opened. Please try again.") : _push(ConversationScreen(id: chat['id'] as int)),
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: _OutlineAction(
                      icon: Icons.calendar_today_outlined,
                      label: 'Reschedule',
                      onPressed: () => _push(therapy.nextConfirmed == null ? const ScheduleScreen() : const RescheduleScreen()),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 24),
            ],
            if (!mine && chat != null) ...[
              _OutlineAction(icon: Icons.chat_bubble_outline, label: 'See your past messages', onPressed: () => _push(ConversationScreen(id: chat['id'] as int))),
              const SizedBox(height: 24),
            ],
            if (!mine && _public) ...[
              _OutlineAction(
                icon: Icons.help_outline,
                label: enquiry == null ? 'Send an enquiry' : 'Open your enquiry',
                onPressed: () async {
                  await Navigator.of(context).push(MaterialPageRoute(
                    builder: (_) => MobileFrame(child: EnquiryScreen(id: enquiry?['id'] as int?, psychologistId: therapist.id, name: therapist.name)),
                  ));
                  await runQuietly(therapy.loadEnquiries);
                },
              ),
              const SizedBox(height: 24),
            ],
            Text('ABOUT', style: AppTextStyles.label()),
            const SizedBox(height: 10),
            Text(therapist.bio.isEmpty ? 'No bio yet.' : therapist.bio, style: const TextStyle(fontSize: 14, color: AppColors.textDark, height: 1.5)),
            const SizedBox(height: 22),
            Text('SPECIALTIES', style: AppTextStyles.label()),
            const SizedBox(height: 10),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                for (final s in specialties)
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
                    decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(20)),
                    child: Text(s, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: AppColors.textDark)),
                  ),
              ],
            ),
            const SizedBox(height: 22),
            Text('LANGUAGES', style: AppTextStyles.label()),
            const SizedBox(height: 10),
            Text(therapist.languages.replaceAll(', ', ' · '), style: const TextStyle(fontSize: 14, color: AppColors.textDark)),
            const SizedBox(height: 28),
            if (mine) ...[
              PrimaryButton(label: 'Book another session', icon: null, onPressed: () => _push(const ScheduleScreen())),
              TextButton(onPressed: () => _push(const PastSessionsScreen()), child: const Text('Past sessions', style: TextStyle(color: AppColors.textDark))),
              TextButton(onPressed: _busy ? null : _end, child: const Text('End care', style: TextStyle(color: AppColors.sos))),
            ] else if (pendingHere) ...[
              const Text('Your request is waiting for an answer.', textAlign: TextAlign.center),
              TextButton(
                onPressed: _busy ? null : () => _run(therapy.cancelCareRequest, 'Request cancelled.'),
                child: const Text('Cancel request', style: TextStyle(color: AppColors.sos)),
              ),
            ] else if (therapy.current != null)
              const Text('You already have a psychologist. End care with them before requesting another.', textAlign: TextAlign.center)
            else if (therapy.pendingCare != null)
              const Text('You have a request waiting. Cancel it before sending another.', textAlign: TextAlign.center)
            else if (!therapist.accepting)
              const Text('Not accepting new patients right now.', textAlign: TextAlign.center)
            else
              PrimaryButton(label: 'Send care request', icon: null, loading: _busy, onPressed: () => _request(therapist.id)),
            // Only for someone they are or were in care with, like the server's rule.
            if (mine || chat != null)
              TextButton(
                onPressed: () => showReportPsychologist(context, psychologistId: therapist.id),
                child: const Text('Report this psychologist', style: TextStyle(color: AppColors.textMuted)),
              ),
          ]),
        ),
      ),
    );
  }
}

class _Header extends StatelessWidget {
  const _Header({required this.title, this.action});
  final String title;
  final Widget? action;

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        IconButton(
          onPressed: () => Navigator.of(context).maybePop(),
          icon: const Icon(Icons.chevron_left, color: AppColors.textDark),
        ),
        Expanded(
          child: Text(
            title,
            textAlign: TextAlign.center,
            style: const TextStyle(letterSpacing: 1, color: AppColors.textLabel, fontWeight: FontWeight.w600, fontSize: 12),
          ),
        ),
        action ?? const SizedBox(width: 48),
      ],
    );
  }
}

class _OutlineAction extends StatelessWidget {
  const _OutlineAction({required this.icon, required this.label, required this.onPressed});
  final IconData icon;
  final String label;
  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) {
    return OutlinedButton.icon(
      onPressed: onPressed,
      icon: Icon(icon, size: 16, color: AppColors.textDark),
      label: Text(label, style: const TextStyle(color: AppColors.textDark)),
      style: OutlinedButton.styleFrom(
        padding: const EdgeInsets.symmetric(vertical: 14),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
        side: const BorderSide(color: AppColors.border),
      ),
    );
  }
}

/// Shown when the patient has no psychologist yet.
class _NoTherapist extends StatelessWidget {
  const _NoTherapist();

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(24, 8, 24, 30),
          children: cascade([
            const _Header(title: 'YOUR THERAPIST'),
            const SizedBox(height: 40),
            Center(
              child: Container(
                width: 84,
                height: 84,
                decoration: const BoxDecoration(color: AppColors.chipUnselected, shape: BoxShape.circle),
                child: const Icon(Icons.person_search_outlined, size: 36, color: AppColors.primaryDark),
              ),
            ),
            const SizedBox(height: 20),
            Text('No therapist yet', textAlign: TextAlign.center, style: AppTextStyles.heading(size: 26)),
            const SizedBox(height: 10),
            Text(
              'Once a psychologist accepts your request, their details, messages and sessions will appear here.',
              textAlign: TextAlign.center,
              style: AppTextStyles.body(),
            ),
            const SizedBox(height: 28),
            PrimaryButton(
              label: 'Find a therapist',
              onPressed: () => Navigator.of(context).push(
                MaterialPageRoute(builder: (_) => const MobileFrame(child: BrowseTherapistsScreen())),
              ),
            ),
          ]),
        ),
      ),
    );
  }
}
