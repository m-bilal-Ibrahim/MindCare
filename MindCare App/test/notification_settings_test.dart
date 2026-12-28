import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

import 'package:mindcare_mobile/core/services/api_client.dart';
import 'package:mindcare_mobile/screens/settings/notification_settings_screen.dart';

class _Tokens implements TokenStore {
  @override
  Future<String?> access() async => 'a';
  @override
  Future<String?> refresh() async => 'r';
  @override
  Future<void> save({required String access, String? refresh}) async {}
  @override
  Future<void> clear() async {}
}

void main() {
  Future<List<Map<String, dynamic>>> open(WidgetTester tester, Map<String, bool> prefs) async {
    final patches = <Map<String, dynamic>>[];
    tester.view.physicalSize = const Size(320, 5000);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final api = ApiClient(
      tokens: _Tokens(),
      client: MockClient((req) async {
        if (req.method == 'PATCH') {
          final body = jsonDecode(req.body) as Map<String, dynamic>;
          patches.add(body);
          prefs.addAll(body.cast<String, bool>());
        }
        return http.Response(jsonEncode(prefs), 200);
      }),
    );
    await tester.pumpWidget(MaterialApp(home: NotificationSettingsScreen(api: api)));
    await tester.pumpAndSettle();
    return patches;
  }

  testWidgets('only what the server has gets a switch, and it saves', (tester) async {
    final patches = await open(tester, {'check_in_reminders': true, 'care_plan_reminders': true, 'session_reminder_emails': true});
    expect(find.byType(Switch), findsNWidgets(4)); // the three and "All"
    expect(find.text('Coming later'), findsNWidgets(2));

    await tester.tap(find.text('Check-in reminder'));
    await tester.pumpAndSettle();
    expect(patches, [
      {'check_in_reminders': false},
    ]);
    expect(find.text('2 of 3 on'), findsOneWidget);

    await tester.tap(find.byType(Switch).first); // all off
    await tester.pumpAndSettle();
    expect(patches.last, {'session_reminder_emails': false, 'check_in_reminders': false, 'care_plan_reminders': false});
  });

  testWidgets('a new server setting becomes a switch by itself', (tester) async {
    final patches = await open(tester, {'check_in_reminders': true, 'reward_notifications': true});
    await tester.tap(find.text('Streaks & rewards'));
    await tester.pumpAndSettle();
    expect(patches, [
      {'reward_notifications': false},
    ]);
  });
}
