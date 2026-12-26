import 'package:flutter/material.dart';

import '../../core/services/api_client.dart';
import '../../core/theme/app_colors.dart';
import '../../core/utils/app_feedback.dart';
import '../../widgets/common/async_view.dart';
import 'schedule_screen.dart' show sessionTimeLabel;

/// Sessions that are over: completed, missed, cancelled or expired.
class PastSessionsScreen extends StatelessWidget {
  const PastSessionsScreen({super.key});

  static const _labels = {'completed': 'Completed', 'no_show': 'Missed', 'cancelled': 'Cancelled', 'expired': 'Expired'};

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.background,
      appBar: AppBar(backgroundColor: AppColors.background, title: const Text('Past sessions')),
      body: AsyncView<List<Map<String, dynamic>>>(
        load: () async => rowsOf(await ApiClient.instance.get('/appointments/sessions/', query: {'page_size': '50'})).where((s) => _labels.containsKey(s['status'])).toList(),
        builder: (context, sessions, _) => sessions.isEmpty
            ? const Center(child: MessageView(text: 'No past sessions yet.', icon: Icons.history))
            : ListView(
                padding: const EdgeInsets.all(20),
                children: [
                  for (final s in sessions)
                    Card(
                      color: Colors.white,
                      child: ListTile(
                        title: Text(sessionTimeLabel(s['starts_at'] as String)),
                        subtitle: Text('${(s['psychologist'] as Map<String, dynamic>)['full_name']} · ${s['duration_minutes']} min'),
                        trailing: Text(_labels[s['status']]!),
                      ),
                    ),
                ],
              ),
      ),
    );
  }
}
