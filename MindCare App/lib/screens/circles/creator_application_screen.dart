import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../widgets/common/skeleton.dart';
import '../../widgets/motion/motion.dart';
import '../../core/services/api_client.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/date_labels.dart';
import '../../core/utils/validators.dart';
import '../../main.dart';
import '../../models/community_data.dart';
import '../../providers/circles_provider.dart';
import '../../widgets/common/primary_button.dart';
import '../../widgets/profile/profile_widgets.dart';
import '../../widgets/wellness/wellness_widgets.dart' show WellnessError;
import '../profile/profile_privacy_screen.dart';
import 'create_circle_screen.dart';

/// "Become a creator": status from me/, the application form, and the
/// admin's reason when it was not approved.
class CreatorApplicationScreen extends StatefulWidget {
  const CreatorApplicationScreen({super.key});

  @override
  State<CreatorApplicationScreen> createState() => _CreatorApplicationScreenState();
}

class _CreatorApplicationScreenState extends State<CreatorApplicationScreen> {
  final _story = TextEditingController();
  final _motivation = TextEditingController();
  bool _sending = false;
  final Set<String> _touched = {};
  Map<String, String> _server = const {};
  String? _error;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) context.read<CirclesProvider>().loadMe();
    });
  }

  @override
  void dispose() {
    _story.dispose();
    _motivation.dispose();
    super.dispose();
  }

  String? _storyRule() => Validators.freeText(_story.text, label: 'Story', min: 100, max: 3000, optional: false);
  String? _motivationRule() => Validators.freeText(_motivation.text, label: 'Motivation', min: 20, max: 1000, optional: false);

  Future<void> _send() async {
    setState(() => _touched.addAll({'story', 'motivation'}));
    if (_storyRule() != null || _motivationRule() != null) return;
    final p = context.read<CirclesProvider>();
    setState(() {
      _sending = true;
      _error = null;
    });
    try {
      await p.api.apply(story: Validators.normalizeMultiline(_story.text), motivation: Validators.normalizeMultiline(_motivation.text));
      _story.clear();
      _motivation.clear();
      _touched.clear();
      await p.loadMe();
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Thanks. An admin will review your application.')));
    } on ApiException catch (e) {
      if (mounted) {
        setState(() {
          _server = e.fieldErrors;
          _error = e.fieldErrors.containsKey('story') || e.fieldErrors.containsKey('motivation') ? null : e.message;
        });
      }
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final p = context.watch<CirclesProvider>();
    final me = p.me.data;
    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(24, 8, 24, 32),
          children: cascade([
            const ProfileTopBar(label: 'BECOME A CREATOR'),
            const SizedBox(height: 8),
            Text('Run a circle.', style: AppTextStyles.heading(size: 28)),
            const SizedBox(height: 6),
            Text(
              'Creators start circles and plan meet-ups. An admin reads every application. '
              'Your real name is shown on circles you create.',
              style: AppTextStyles.body(),
            ),
            const SizedBox(height: 20),
            if (me == null && p.me.error != null)
              WellnessError(message: p.me.error!, sessionExpired: p.me.sessionExpired, onRetry: p.loadMe)
            else if (me == null)
              const Shimmer(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    SizedBox(height: 16),
                    SkeletonBox(width: 90, height: 10),
                    SizedBox(height: 10),
                    SkeletonBox(height: 140, radius: 14),
                    SizedBox(height: 26),
                    SkeletonBox(width: 230, height: 10),
                    SizedBox(height: 10),
                    SkeletonBox(height: 96, radius: 14),
                    SizedBox(height: 40),
                    SkeletonBox(height: 58, radius: 18),
                  ],
                ),
              )
            else
              ..._content(me),
          ]),
        ),
      ),
    );
  }

  List<Widget> _content(CommunityMe me) {
    final app = me.application;
    final status = _StatusCard.forStatus(app);
    return [
      if (status != null) status,
      if (me.canCreate) ...[
        const SizedBox(height: 16),
        PrimaryButton(
          label: 'Start a circle',
          onPressed: () => Navigator.of(context).pushReplacement(MaterialPageRoute(builder: (_) => const MobileFrame(child: CreateCircleScreen()))),
        ),
      ],
      // The server takes no application, and no new circle, from a private profile.
      if (!me.isProfilePublic && me.ban == null && app?.status != 'pending') ...[
        const SizedBox(height: 12),
        _Notice(
          text: 'Make your profile public first. Your real name is shown on circles you create.',
          action: 'Profile visibility',
          onTap: () async {
            await Navigator.of(context).push(MaterialPageRoute(builder: (_) => const MobileFrame(child: ProfilePrivacyScreen())));
            if (mounted) context.read<CirclesProvider>().loadMe();
          },
        ),
      ],
      if (me.canApply) ...[
        const SizedBox(height: 16),
        const FieldLabel('YOUR STORY'),
        TextField(
          controller: _story,
          minLines: 5,
          maxLines: 10,
          maxLength: 3000,
          onChanged: (_) => setState(() {
            _touched.add('story');
            _server = Map.of(_server)..remove('story');
          }),
          decoration: profileInputDecoration('What have you been through, and what helped? (at least 100 characters)', error: _server['story'] ?? (_touched.contains('story') ? _storyRule() : null)),
        ),
        const SizedBox(height: 12),
        const FieldLabel('WHY DO YOU WANT TO RUN A CIRCLE?'),
        TextField(
          controller: _motivation,
          minLines: 3,
          maxLines: 6,
          maxLength: 1000,
          onChanged: (_) => setState(() {
            _touched.add('motivation');
            _server = Map.of(_server)..remove('motivation');
          }),
          decoration: profileInputDecoration('A few lines', error: _server['motivation'] ?? (_touched.contains('motivation') ? _motivationRule() : null)),
        ),
        const FieldHint('Only admins read this. It is stored encrypted.'),
        if (_error != null) ...[const SizedBox(height: 10), Text(_error!, style: const TextStyle(color: AppColors.sos, fontSize: 13))],
        const SizedBox(height: 20),
        PrimaryButton(label: 'Send application', icon: Icons.send_rounded, loading: _sending, onPressed: _send),
      ] else if (!me.canCreate && me.canApplyFrom != null) ...[
        const SizedBox(height: 12),
        Text('You can apply again from ${DateLabels.day(me.canApplyFrom!)}.', style: AppTextStyles.body(size: 13)),
      ],
    ];
  }
}

class _StatusCard extends StatelessWidget {
  const _StatusCard({required this.icon, required this.title, required this.body, this.reason});
  final IconData icon;
  final String title;
  final String body;
  final String? reason;

  static Widget? forStatus(CreatorApplication? app) => switch (app?.status) {
    'pending' => const _StatusCard(icon: Icons.hourglass_top, title: 'Waiting for review', body: 'An admin will read your application soon.'),
    'approved' => const _StatusCard(icon: Icons.verified_outlined, title: "You're a creator", body: 'You can start circles and organise activities.'),
    'rejected' => _StatusCard(icon: Icons.info_outline, title: 'Not approved this time', body: 'The admin left this reason:', reason: app!.reviewReason),
    'revoked' => _StatusCard(icon: Icons.info_outline, title: 'Creator approval removed', body: 'The admin left this reason:', reason: app!.reviewReason),
    _ => null,
  };

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(color: AppColors.cardBackground, borderRadius: BorderRadius.circular(18)),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, color: AppColors.textDark, size: 20),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  title,
                  style: const TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark),
                ),
                const SizedBox(height: 2),
                Text(reason == null && body.endsWith(':') ? 'No reason was given.' : body, style: AppTextStyles.body(size: 13)),
                if (reason != null) ...[const SizedBox(height: 6), Text('“$reason”', style: AppTextStyles.body(size: 13, color: AppColors.textDark))],
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _Notice extends StatelessWidget {
  const _Notice({required this.text, required this.action, required this.onTap});
  final String text;
  final String action;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(color: AppColors.infoBoxBackground, borderRadius: BorderRadius.circular(16)),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(text, style: const TextStyle(fontSize: 13, color: AppColors.infoBoxText)),
          TextButton(
            onPressed: onTap,
            style: TextButton.styleFrom(padding: EdgeInsets.zero),
            child: Text(action),
          ),
        ],
      ),
    );
  }
}
