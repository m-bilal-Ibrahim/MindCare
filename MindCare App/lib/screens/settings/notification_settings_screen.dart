import 'package:flutter/material.dart';

import '../../core/services/api_client.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/app_feedback.dart';
import '../../widgets/common/async_view.dart';

/// Reminder switches (/notifications/preferences/).
class NotificationSettingsScreen extends StatefulWidget {
  const NotificationSettingsScreen({super.key});

  @override
  State<NotificationSettingsScreen> createState() => _NotificationSettingsScreenState();
}

class _NotificationSettingsScreenState extends State<NotificationSettingsScreen> {
  static const _path = '/notifications/preferences/';
  static const _switches = {
    'check_in_reminders': ('Check-in reminder', "At 8 PM if you haven't checked in today."),
    'care_plan_reminders': ('Care plan reminder', 'At 6 PM when tasks are waiting.'),
    'session_reminder_emails': ('Session reminder email', 'A day before a confirmed session.'),
  };

  /// What the patient just flipped, before the server answers.
  final Map<String, bool> _local = {};

  Future<void> _set(String key, bool value) async {
    setState(() => _local[key] = value);
    final ok = await runAction(context, () => ApiClient.instance.patch(_path, {key: value}));
    if (!ok && mounted) setState(() => _local[key] = !value);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.background,
      appBar: AppBar(backgroundColor: AppColors.background, title: const Text('Reminders')),
      body: AsyncView<Map<String, dynamic>>(
        load: () async => await ApiClient.instance.get(_path) as Map<String, dynamic>,
        builder: (context, prefs, _) => ListView(
          padding: const EdgeInsets.all(20),
          children: [
            for (final e in _switches.entries)
              SwitchListTile(
                title: Text(e.value.$1),
                subtitle: Text(e.value.$2),
                value: _local[e.key] ?? prefs[e.key] == true,
                activeTrackColor: AppColors.progressActive,
                onChanged: (v) => _set(e.key, v),
              ),
            const SizedBox(height: 12),
            Text('Reminders about sessions and care requests in the app are always on.', style: AppTextStyles.body(size: 12)),
          ],
        ),
      ),
    );
  }
}
