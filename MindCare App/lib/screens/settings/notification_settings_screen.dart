import 'package:flutter/material.dart';

import '../../widgets/motion/motion.dart';
import '../../core/services/api_client.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/app_feedback.dart';
import '../../widgets/common/async_view.dart';
import '../../widgets/motion/page_band.dart';
import '../../widgets/profile/profile_widgets.dart' show ProfileTopBar;
import '../../widgets/common/page_skeletons.dart';

/// Notification switches (/notifications/preferences/). The server decides
/// which exist: a [_Category] it doesn't return yet shows its status instead,
/// and turns into a switch by itself once the server has the key.
class NotificationSettingsScreen extends StatefulWidget {
  const NotificationSettingsScreen({super.key, this.api});
  final ApiClient? api;

  @override
  State<NotificationSettingsScreen> createState() => _NotificationSettingsScreenState();
}

class _NotificationSettingsScreenState extends State<NotificationSettingsScreen> {
  static const _path = '/notifications/preferences/';
  late final ApiClient _api = widget.api ?? ApiClient.instance;

  static const _categories = [
    _Category('session_reminder_emails', Icons.event_outlined, AppColors.progressActive, 'Session reminders', 'Email a day before a confirmed session.'),
    _Category('check_in_reminders', Icons.mood, AppColors.moodContent, 'Check-in reminder', "At 8 PM if you haven't checked in today."),
    _Category('care_plan_reminders', Icons.task_alt, AppColors.accentWarm, 'Care plan reminder', 'At 6 PM when tasks are waiting.'),
    _Category('reward_notifications', Icons.emoji_events_outlined, AppColors.amberSegment, 'Streaks & rewards', 'New levels and badges.', status: 'Always on'),
    _Category('community_notifications', Icons.groups_outlined, AppColors.sos, 'Circles activity', 'Comments on your posts and cancelled activities.', status: 'Always on'),
    _Category('aida_check_ins', Icons.auto_awesome, AppColors.accentDeep, 'Aida check-ins', 'Coming soon. Your choice is saved for when it starts.', status: 'Coming soon'),
    _Category('product_updates', Icons.lightbulb_outline, AppColors.accent, 'Tips & product updates', 'Coming soon. Your choice is saved for when it starts.', status: 'Coming soon'),
  ];

  /// What the patient just flipped, before the server answers.
  final Map<String, bool> _local = {};

  Future<void> _set(Iterable<String> keys, bool value) async {
    final before = Map<String, bool>.of(_local);
    setState(() {
      for (final k in keys) {
        _local[k] = value;
      }
    });
    final ok = await runAction(context, () => _api.patch(_path, {for (final k in keys) k: value}));
    if (!ok && mounted) {
      setState(() {
        for (final k in keys) {
          before.containsKey(k) ? _local[k] = before[k]! : _local.remove(k);
        }
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: AsyncView<Map<String, dynamic>>(
          page: true,
          title: 'NOTIFICATIONS',
          skeleton: const SwitchListSkeleton(),
          load: () async => await _api.get(_path) as Map<String, dynamic>,
          builder: (context, prefs, _) {
            bool on(String key) => _local[key] ?? prefs[key] == true;
            final live = [for (final c in _categories) if (prefs.containsKey(c.key)) c];
            final rest = [for (final c in _categories) if (!prefs.containsKey(c.key)) c];
            final keys = [for (final c in live) c.key];

            return ListView(
              padding: const EdgeInsets.fromLTRB(24, 8, 24, 30),
              children: cascade([
                const ProfileTopBar(label: 'NOTIFICATIONS'),
                const SizedBox(height: 8),
                const PageBand(
                  title: 'Stay in the loop.',
                  subtitle: 'Only the nudges you want.',
                  colors: BandColors.schedule,
                  icons: [Icons.notifications_active_outlined, Icons.event_outlined, Icons.favorite_border],
                ),
                const SizedBox(height: 20),
                _Row(
                  icon: Icons.notifications_none,
                  color: AppColors.primaryDark,
                  title: 'All reminders',
                  about: keys.every(on) ? 'Everything below is on' : '${keys.where(on).length} of ${keys.length} on',
                  value: keys.any(on),
                  onChanged: (v) => _set(keys, v),
                ),
                const SizedBox(height: 14),
                Text('YOUR REMINDERS', style: AppTextStyles.label()),
                const SizedBox(height: 12),
                for (final c in live) _Row(icon: c.icon, color: c.color, title: c.title, about: c.about, value: on(c.key), onChanged: (v) => _set([c.key], v)),
                if (rest.isNotEmpty) ...[
                  const SizedBox(height: 14),
                  Text('NO SWITCH YET', style: AppTextStyles.label()),
                  const SizedBox(height: 12),
                  for (final c in rest) _Row(icon: c.icon, color: c.color, title: c.title, about: c.about, status: c.status),
                ],
                const SizedBox(height: 12),
                Text('Reminders about sessions and care requests in the app are always on.', style: AppTextStyles.body(size: 12)),
              ]),
            );
          },
        ),
      ),
    );
  }
}

class _Category {
  const _Category(this.key, this.icon, this.color, this.title, this.about, {this.status = ''});
  final String key;
  final IconData icon;
  final Color color;
  final String title;
  final String about;

  /// What happens today while the server has no switch for it.
  final String status;
}

/// One kind of notification: a switch, or its [status] when it has none.
class _Row extends StatelessWidget {
  const _Row({required this.icon, required this.color, required this.title, required this.about, this.value = false, this.onChanged, this.status});
  final IconData icon;
  final Color color;
  final String title;
  final String about;
  final bool value;
  final ValueChanged<bool>? onChanged;
  final String? status;

  @override
  Widget build(BuildContext context) {
    final lit = value || status == 'Always on';
    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: MergeSemantics(
        child: PressScale(
          tint: color,
          onTap: onChanged == null ? null : () => onChanged!(!value),
          child: Container(
            padding: const EdgeInsets.all(14),
            decoration: BoxDecoration(color: status == null ? Colors.white : AppColors.cardBackground, borderRadius: BorderRadius.circular(20)),
            child: Row(
              children: [
                // The icon lights up and swings when switched on.
                AnimatedRotation(
                  turns: value ? 1 : 0,
                  duration: const Duration(milliseconds: 520),
                  curve: Curves.easeOutBack,
                  child: AnimatedContainer(
                    duration: const Duration(milliseconds: 300),
                    width: 42,
                    height: 42,
                    decoration: BoxDecoration(color: lit ? color.withValues(alpha: 0.16) : AppColors.progressTrack.withValues(alpha: 0.6), shape: BoxShape.circle),
                    child: Icon(icon, size: 21, color: lit ? color : AppColors.textMuted),
                  ),
                ),
                const SizedBox(width: 14),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(title, style: const TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark, fontSize: 14)),
                      const SizedBox(height: 2),
                      Text(about, style: AppTextStyles.body(size: 12)),
                    ],
                  ),
                ),
                const SizedBox(width: 8),
                if (onChanged != null)
                  Switch(value: value, activeThumbColor: Colors.white, activeTrackColor: AppColors.progressActive, onChanged: onChanged)
                else
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                    decoration: BoxDecoration(color: AppColors.chipUnselected, borderRadius: BorderRadius.circular(12)),
                    child: Text(status ?? '', style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w600, color: AppColors.chipTextUnselected)),
                  ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
