import 'package:flutter/material.dart';

import '../../widgets/common/page_skeletons.dart';
import '../../core/services/api_client.dart';
import '../../core/theme/app_colors.dart';
import '../../core/utils/app_feedback.dart';
import '../../widgets/common/async_view.dart';
import 'in_session_screen.dart';
import 'schedule_screen.dart';

/// Opens the session a reminder is about. One that is no longer confirmed (or
/// can't be found) falls back to the schedule.
class RemindedSessionScreen extends StatelessWidget {
  const RemindedSessionScreen({super.key, required this.sessionId});
  final int sessionId;

  Future<Map<String, dynamic>?> _load() async {
    final body = await ApiClient.instance.get('/appointments/sessions/', query: {'page_size': '50'});
    return rowsOf(body).where((s) => s['id'] == sessionId && s['status'] == 'confirmed').firstOrNull;
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        backgroundColor: AppColors.background,
        // A way back while it loads or if it can't.
        appBar: AppBar(backgroundColor: AppColors.background),
        body: AsyncView<Map<String, dynamic>?>(
          skeleton: const SessionSkeleton(),
          load: _load,
          builder: (context, session, _) => session == null ? const ScheduleScreen() : InSessionScreen(session: session),
        ),
      );
}
