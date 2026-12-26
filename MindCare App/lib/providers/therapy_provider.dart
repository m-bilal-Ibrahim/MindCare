import 'package:flutter/material.dart';

import '../core/services/api_client.dart';
import '../core/utils/app_feedback.dart';
import '../models/therapy_data.dart';

/// The next booked session, for the Home card (/appointments/sessions/).
class TherapyProvider extends ChangeNotifier {
  TherapyProvider([ApiClient? api]) : _api = api ?? ApiClient.instance;

  final ApiClient _api;

  UpcomingSession? upcomingSession;

  Future<void> load() async {
    try {
      final now = DateTime.now();
      final upcoming = [
        for (final s in rowsOf(await _api.get('/appointments/sessions/')))
          if (const {'requested', 'proposed', 'confirmed'}.contains(s['status']) && DateTime.parse(s['starts_at'] as String).isAfter(now)) s,
      ]..sort((a, b) => (a['starts_at'] as String).compareTo(b['starts_at'] as String));
      upcomingSession = upcoming.isEmpty
          ? null
          : UpcomingSession(
              startsAt: DateTime.parse(upcoming.first['starts_at'] as String).toLocal(),
              therapistName: (upcoming.first['psychologist'] as Map<String, dynamic>)['full_name'] as String,
              mode: 'Online',
            );
      notifyListeners();
    } on ApiException catch (_) {
      // The card keeps what it had; the sessions screen shows the error.
    }
  }

  /// Forget everything on sign-out.
  void reset() {
    upcomingSession = null;
    notifyListeners();
  }
}
