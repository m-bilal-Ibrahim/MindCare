import 'package:flutter/material.dart';

import '../../core/services/api_client.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../widgets/common/skeleton.dart';
import '../../widgets/profile/profile_widgets.dart' show ProfileErrorCard, ProfileTopBar;

/// The three reminder switches of /notifications/preferences/ (backend
/// handoff: reminders.md).
class NotificationSettingsScreen extends StatefulWidget {
  const NotificationSettingsScreen({super.key, this.api});
  final ApiClient? api;

  @override
  State<NotificationSettingsScreen> createState() => _NotificationSettingsScreenState();
}

class _NotificationSettingsScreenState extends State<NotificationSettingsScreen> {
  static const _path = '/notifications/preferences/';
  static const _switches = [
    (key: 'check_in_reminders', title: 'Mood check-in', text: "In the evening, if you haven't chosen your mood that day."),
    (key: 'care_plan_reminders', title: 'Care plan', text: 'In the evening, if a task for that day is still open.'),
    (key: 'session_reminder_emails', title: 'Session emails', text: 'An email the day before a session.'),
  ];

  late final ApiClient _api = widget.api ?? ApiClient.instance;
  Map<String, bool>? _values;
  ApiException? _error;
  final _saving = <String>{};

  @override
  void initState() {
    super.initState();
    _load();
  }

  static Map<String, bool> _parse(Object? body) => {for (final s in _switches) s.key: (body as Map<String, dynamic>)[s.key] as bool? ?? true};

  Future<void> _load() async {
    if (_error != null) setState(() => _error = null);
    try {
      final values = _parse(await _api.get(_path));
      if (mounted) setState(() => _values = values);
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e);
    }
  }

  Future<void> _set(String key, bool value) async {
    void show(bool v) => _values = {..._values!, key: v};
    setState(() {
      show(value);
      _saving.add(key);
    });
    try {
      await _api.patch(_path, {key: value});
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() => show(!value));
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.message)));
    } finally {
      if (mounted) setState(() => _saving.remove(key));
    }
  }

  @override
  Widget build(BuildContext context) {
    final values = _values;
    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(24, 8, 24, 30),
          children: [
            const ProfileTopBar(label: 'NOTIFICATIONS'),
            const SizedBox(height: 8),
            Text('Your reminders.', style: AppTextStyles.heading(size: 28)),
            const SizedBox(height: 8),
            Text('They appear under the bell on Home when you open the app.', style: AppTextStyles.body()),
            const SizedBox(height: 20),
            if (_error != null)
              ProfileErrorCard(message: _error!.message, sessionExpired: _error!.isSessionExpired, onRetry: _load, title: "Couldn't load your reminders")
            else if (values == null)
              const Shimmer(child: SkeletonBox(height: 216, radius: 20))
            else
              Material(
                color: Colors.white,
                borderRadius: BorderRadius.circular(20),
                clipBehavior: Clip.antiAlias,
                child: Column(
                  children: [
                    for (final (i, s) in _switches.indexed) ...[
                      if (i > 0) const Divider(height: 1, indent: 16, endIndent: 16, color: AppColors.border),
                      SwitchListTile(
                        value: values[s.key]!,
                        activeThumbColor: AppColors.primaryDark,
                        onChanged: _saving.contains(s.key) ? null : (v) => _set(s.key, v),
                        title: Text(s.title, style: const TextStyle(fontWeight: FontWeight.w600, color: AppColors.textDark, fontSize: 14)),
                        subtitle: Text(s.text, style: AppTextStyles.body(size: 12)),
                      ),
                    ],
                  ],
                ),
              ),
            const SizedBox(height: 14),
            Text('Reminders in the app about a session you booked are always on.', style: AppTextStyles.body(size: 12)),
          ],
        ),
      ),
    );
  }
}
