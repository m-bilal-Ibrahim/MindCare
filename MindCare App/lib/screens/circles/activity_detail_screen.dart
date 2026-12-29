import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../widgets/motion/motion.dart';
import '../../core/services/api_client.dart';
import '../../core/services/community_api.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/date_labels.dart';
import '../../models/community_data.dart';
import '../../providers/circles_provider.dart';
import '../../widgets/circles/circle_tag_card.dart';
import '../../widgets/circles/post_options_sheet.dart';
import '../../widgets/common/primary_button.dart';
import '../../widgets/common/skeleton.dart';
import '../../widgets/profile/profile_widgets.dart';
import '../../widgets/wellness/wellness_widgets.dart' show WellnessError, WellnessMessage;
import 'circle_detail_screen.dart' show SafetyNoticeBox;

/// One activity: details, sign up / cancel, and for the organiser the
/// attendees and "Cancel activity". The meeting place shows once you're in.
class ActivityDetailScreen extends StatefulWidget {
  const ActivityDetailScreen({super.key, required this.id});
  final int id;

  @override
  State<ActivityDetailScreen> createState() => _ActivityDetailScreenState();
}

class _ActivityDetailScreenState extends State<ActivityDetailScreen> {
  late final CommunityApi _api = context.read<CirclesProvider>().api;
  Activity? _a;
  String? _safetyNotice;
  ApiException? _error;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final a = await _api.activity(widget.id);
      if (!mounted) return;
      setState(() {
        _a = a;
        _error = null;
      });
      // The notice comes with the circle's activity list.
      final page = await _api.activities(a.circleId);
      if (mounted) setState(() => _safetyNotice = page.extra['safety_notice'] as String?);
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() => _a == null ? _error = e : _safetyNotice ??= ''); // '' = notice couldn't load
    }
  }

  Future<void> _run(Future<void> Function() call, String done) async {
    setState(() => _busy = true);
    try {
      await call();
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(done)));
      await _load();
    } on ApiException catch (e) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.message)));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final a = _a;
    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(24, 8, 24, 32),
          children: cascade([
            Row(
              children: [
                const Expanded(child: ProfileTopBar(label: 'ACTIVITY')),
                if (a != null && !a.isOrganiser)
                  IconButton(
                    tooltip: 'Report activity',
                    onPressed: () => showReportSheet(context, api: _api, target: ReportTarget.activity, id: a.id),
                    icon: const Icon(Icons.flag_outlined, color: AppColors.textMuted),
                  ),
              ],
            ),
            const SizedBox(height: 8),
            if (a == null && _error != null)
              _error!.statusCode == 404
                  ? const WellnessMessage(icon: Icons.event_busy_outlined, title: 'Not available', body: "This activity isn't available any more.")
                  : WellnessError(message: _error!.message, sessionExpired: _error!.isSessionExpired, onRetry: _load)
            else if (a == null)
              const ActivityDetailSkeleton()
            else
              ..._content(a),
          ]),
        ),
      ),
    );
  }

  List<Widget> _content(Activity a) {
    Widget row(IconData icon, String text) => Padding(
          padding: const EdgeInsets.only(bottom: 10),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Icon(icon, size: 18, color: AppColors.textMuted),
              const SizedBox(width: 10),
              Expanded(child: Text(text, style: AppTextStyles.body(color: AppColors.textDark))),
            ],
          ),
        );

    return [
      Text(a.type.label.toUpperCase(), style: AppTextStyles.label()),
      const SizedBox(height: 6),
      Text(a.title, style: AppTextStyles.heading(size: 28)),
      const SizedBox(height: 14),
      if (a.isCancelled)
        const Padding(
          padding: EdgeInsets.only(bottom: 12),
          child: WellnessMessage(icon: Icons.event_busy_outlined, title: 'This activity was cancelled'),
        ),
      if (a.psychologistName != null) row(Icons.verified_outlined, 'Organised by ${a.psychologistName}, psychologist'),
      row(Icons.schedule, '${DateLabels.long(a.startsAt)}, ${DateLabels.time(a.startsAt)}'),
      row(Icons.location_city_outlined, a.cityName),
      row(Icons.place_outlined, a.meetingPlace ?? 'The meeting place is shared once you sign up.'),
      row(Icons.group_outlined, '${a.spotsTaken} of ${a.spots} spots taken'),
      const SizedBox(height: 6),
      Text(a.description, style: AppTextStyles.body(color: AppColors.textDark)),
      const SizedBox(height: 16),
      if (_safetyNotice == null)
        const Shimmer(child: SkeletonBox(height: 56, radius: 16))
      else if (_safetyNotice!.isNotEmpty)
        SafetyNoticeBox(text: _safetyNotice!),
      if (a.isOrganiser && a.publicNames != null) ...[
        const SizedBox(height: 4),
        Text('WHO IS COMING', style: AppTextStyles.label()),
        const SizedBox(height: 8),
        Text(
          [
            ...a.publicNames!,
            if ((a.privateCount ?? 0) > 0) '${a.privateCount} more with a private profile',
          ].join(', ').ifEmpty('Nobody has signed up yet.'),
          style: AppTextStyles.body(color: AppColors.textDark),
        ),
        const SizedBox(height: 16),
      ],
      if (!a.isCancelled) ...[
        if (a.isOrganiser)
          OutlinedButton(
            onPressed: _busy
                ? null
                : () async {
                    final ok = await confirmDialog(context, title: 'Cancel this activity?', body: 'Everyone who signed up is told.', confirm: 'Cancel activity');
                    if (ok) _run(() => _api.cancelActivity(a.id), 'The activity is cancelled.');
                  },
            style: OutlinedButton.styleFrom(
              side: const BorderSide(color: AppColors.sos),
              minimumSize: const Size.fromHeight(52),
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
            ),
            child: const Text('Cancel activity', style: TextStyle(color: AppColors.sos, fontWeight: FontWeight.w700)),
          )
        else if (a.signedUp)
          OutlinedButton(
            onPressed: _busy ? null : () => _run(() => _api.cancelSignUp(a.id), "You're no longer going."),
            style: OutlinedButton.styleFrom(
              side: const BorderSide(color: AppColors.border),
              minimumSize: const Size.fromHeight(52),
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
            ),
            child: const Text("I can't go any more", style: TextStyle(color: AppColors.textDark, fontWeight: FontWeight.w600)),
          )
        else
          PrimaryButton(
            label: a.isFull ? 'Full' : 'Sign up',
            icon: null,
            loading: _busy,
            onPressed: a.isFull ? null : () => _run(() => _api.signUp(a.id), "You're going. The meeting place is above."),
          ),
      ],
    ];
  }
}

extension on String {
  String ifEmpty(String other) => isEmpty ? other : this;
}
