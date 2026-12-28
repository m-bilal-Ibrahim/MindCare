import 'dart:async';

import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/app_feedback.dart';
import '../../core/utils/date_labels.dart';
import '../../providers/therapy_provider.dart';

/// The meeting fields of a session from /appointments/sessions/.
String providerLabel(Map<String, dynamic> session) => switch (session['meeting_provider']) {
      'zoom' => 'Zoom',
      'google_meet' => 'Google Meet',
      'teams' => 'Microsoft Teams',
      'jitsi' => 'Jitsi',
      _ => 'Video call',
    };

DateTime? _joinableFrom(Map<String, dynamic> session) => DateTime.tryParse(session['joinable_from'] as String? ?? '')?.toLocal();

/// When the session is over, so it is no longer offered in the pop-up.
DateTime sessionEnd(Map<String, dynamic> session) =>
    DateTime.parse(session['starts_at'] as String).add(Duration(minutes: session['duration_minutes'] as int? ?? 60));

/// Confirmed, with a link, inside its joining window and not over yet.
bool canJoinNow(Map<String, dynamic> session, DateTime now) {
  final from = _joinableFrom(session);
  return session['status'] == 'confirmed' && session['video_link'] != null && from != null && !now.isBefore(from) && now.isBefore(sessionEnd(session));
}

/// Why there is no link yet.
String missingLinkText(Map<String, dynamic> session) => switch (session['payment_status']) {
      'unpaid' || 'awaiting_confirmation' => 'The meeting link appears once your payment is confirmed.',
      _ => 'The meeting link appears here once your psychologist adds it.',
    };

/// Provider and link of a confirmed session.
class MeetingInfo extends StatelessWidget {
  const MeetingInfo({super.key, required this.session, this.color = AppColors.textDark});
  final Map<String, dynamic> session;
  final Color color;

  @override
  Widget build(BuildContext context) {
    final link = session['video_link'] as String?;
    if (link == null) return Text(missingLinkText(session), style: AppTextStyles.body(size: 12, color: color));
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(providerLabel(session), style: AppTextStyles.body(size: 12, color: color, weight: FontWeight.w700)),
        SelectableText(link, style: AppTextStyles.body(size: 12, color: color)),
      ],
    );
  }
}

/// Opens the meeting link. Off until `joinable_from`, ten minutes before the
/// start, and switches itself on when that moment arrives.
class JoinButton extends StatefulWidget {
  const JoinButton({super.key, required this.session});
  final Map<String, dynamic> session;

  @override
  State<JoinButton> createState() => _JoinButtonState();
}

class _JoinButtonState extends State<JoinButton> {
  Timer? _opens;

  @override
  void initState() {
    super.initState();
    _schedule();
  }

  @override
  void didUpdateWidget(JoinButton old) {
    super.didUpdateWidget(old);
    _schedule();
  }

  void _schedule() {
    _opens?.cancel();
    final wait = _joinableFrom(widget.session)?.difference(DateTime.now());
    // Only a wait within the day needs a timer; later visits rebuild anyway.
    if (wait != null && !wait.isNegative && wait.inHours < 24) {
      _opens = Timer(wait, () {
        if (mounted) setState(() {});
      });
    }
  }

  @override
  void dispose() {
    _opens?.cancel();
    super.dispose();
  }

  Future<void> _join(String link) async {
    if (!await launchUrl(Uri.parse(link), mode: LaunchMode.externalApplication) && mounted) showMessage(context, "Couldn't open the meeting: $link");
  }

  @override
  Widget build(BuildContext context) {
    final link = widget.session['video_link'] as String?;
    final from = _joinableFrom(widget.session);
    final open = link != null && from != null && !DateTime.now().isBefore(from);
    return ElevatedButton.icon(
      onPressed: open ? () => _join(link) : null,
      icon: const Icon(Icons.videocam_outlined, size: 16),
      label: Text(
        open || from == null || link == null ? 'Join' : 'Join from ${DateLabels.time(from)}',
        style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13),
      ),
      style: ElevatedButton.styleFrom(
        backgroundColor: AppColors.progressActive,
        foregroundColor: Colors.white,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
      ),
    );
  }
}

/// The pop-up shown when a session is about to start.
Future<void> showMeetingPopup(BuildContext context, Map<String, dynamic> session) => showDialog<void>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        backgroundColor: AppColors.background,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
        title: const Text('Your session is about to start', style: TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark, fontSize: 18)),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              '${(session['psychologist'] as Map<String, dynamic>)['full_name']} · ${sessionTimeLabel(session['starts_at'] as String)}',
              style: AppTextStyles.body(size: 14, color: AppColors.textDark),
            ),
            const SizedBox(height: 10),
            MeetingInfo(session: session),
            if (session['meeting_provider'] == 'jitsi') ...[
              const SizedBox(height: 8),
              Text('Your psychologist starts the room, so you may wait a moment.', style: AppTextStyles.body(size: 12)),
            ],
          ],
        ),
        actions: [
          TextButton(onPressed: () => Navigator.of(dialogContext).pop(), child: const Text('Not now', style: TextStyle(color: AppColors.textMuted))),
          JoinButton(session: session),
        ],
      ),
    );
