import 'package:flutter/material.dart';

import '../../core/services/api_client.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/app_feedback.dart';
import '../../widgets/common/async_view.dart';
import '../../widgets/common/page_skeletons.dart';

/// Notification switches. The ones with a backend setting use
/// /notifications/preferences/; the rest are not available yet.
class NotificationSettingsScreen extends StatefulWidget {
  const NotificationSettingsScreen({super.key});

  @override
  State<NotificationSettingsScreen> createState() => _NotificationSettingsScreenState();
}

class _NotificationSettingsScreenState extends State<NotificationSettingsScreen> {
  static const _path = '/notifications/preferences/';

  /// Preference key (null when the backend has none), title, subtitle.
  static const _categories = <(String?, String, String)>[
    ('session_reminder_emails', 'Session reminders', 'Email a day before a confirmed session.'),
    ('check_in_reminders', 'Check-in reminder', "At 8 PM if you haven't checked in today."),
    ('care_plan_reminders', 'Care plan reminder', 'At 6 PM when tasks are waiting.'),
    (null, 'Aida check-ins', 'Not available yet'),
    (null, 'Streaks & rewards', 'Not available yet'),
    (null, 'Circles activity', 'Not available yet'),
    (null, 'Tips & product updates', 'Not available yet'),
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
    final ok = await runAction(context, () => ApiClient.instance.patch(_path, {for (final k in keys) k: value}));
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
          load: () async => await ApiClient.instance.get(_path) as Map<String, dynamic>,
          builder: (context, prefs, _) {
            bool on(String key) => _local[key] ?? prefs[key] == true;
            final keys = [for (final c in _categories) if (c.$1 != null) c.$1!];

            return ListView(
              padding: const EdgeInsets.fromLTRB(24, 8, 24, 30),
              children: [
                Row(
                  children: [
                    IconButton(
                      onPressed: () => Navigator.of(context).maybePop(),
                      icon: const Icon(Icons.chevron_left, color: AppColors.textDark),
                    ),
                    const Expanded(
                      child: Text(
                        'NOTIFICATIONS',
                        textAlign: TextAlign.center,
                        style: TextStyle(letterSpacing: 1, color: AppColors.textLabel, fontWeight: FontWeight.w600, fontSize: 12),
                      ),
                    ),
                    const SizedBox(width: 48),
                  ],
                ),
                const SizedBox(height: 8),
                Text('Stay in the loop.', style: AppTextStyles.heading(size: 28)),
                const SizedBox(height: 8),
                Text('Choose what MindCare can notify you about.', style: AppTextStyles.body()),
                const SizedBox(height: 20),
                Material(
                  color: Colors.white,
                  borderRadius: BorderRadius.circular(18),
                  child: SwitchListTile(
                    title: const Text('All notifications', style: TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark)),
                    value: keys.any(on),
                    activeThumbColor: AppColors.primaryDark,
                    onChanged: (v) => _set(keys, v),
                  ),
                ),
                const SizedBox(height: 18),
                Text('BY CATEGORY', style: AppTextStyles.label()),
                const SizedBox(height: 12),
                Material(
                  color: Colors.white,
                  borderRadius: BorderRadius.circular(20),
                  child: Column(
                    children: [
                      for (var i = 0; i < _categories.length; i++) ...[
                        SwitchListTile(
                          title: Text(_categories[i].$2, style: const TextStyle(fontWeight: FontWeight.w600, color: AppColors.textDark, fontSize: 14)),
                          subtitle: Text(_categories[i].$3, style: const TextStyle(fontSize: 12, color: AppColors.textMuted)),
                          value: _categories[i].$1 != null && on(_categories[i].$1!),
                          activeThumbColor: AppColors.primaryDark,
                          onChanged: _categories[i].$1 == null ? null : (v) => _set([_categories[i].$1!], v),
                        ),
                        if (i != _categories.length - 1) const Divider(height: 1, indent: 16, endIndent: 16, color: AppColors.border),
                      ],
                    ],
                  ),
                ),
                const SizedBox(height: 12),
                Text('Reminders about sessions and care requests in the app are always on.', style: AppTextStyles.body(size: 12)),
              ],
            );
          },
        ),
      ),
    );
  }
}
