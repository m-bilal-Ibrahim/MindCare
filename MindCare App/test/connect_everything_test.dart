import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:mindcare_mobile/core/services/api_client.dart';
import 'package:mindcare_mobile/providers/account_provider.dart';
import 'package:mindcare_mobile/providers/therapy_provider.dart';
import 'package:mindcare_mobile/screens/care/past_sessions_screen.dart';
import 'package:mindcare_mobile/widgets/care/report_psychologist_sheet.dart';
import 'package:mindcare_mobile/widgets/home/home_action_cards.dart';
import 'package:provider/provider.dart';

class _Tokens implements TokenStore {
  @override
  Future<String?> access() async => 'token';
  @override
  Future<String?> refresh() async => null;
  @override
  Future<void> save({required String access, String? refresh}) async {}
  @override
  Future<void> clear() async {}
}

http.Response _json(Object body, [int status = 200]) => http.Response.bytes(utf8.encode(jsonEncode(body)), status);

ApiClient _api(FutureOr<http.Response> Function(http.Request) handler) => ApiClient(client: MockClient((r) async => handler(r)), tokens: _Tokens());

void main() {
  testWidgets('Past sessions show what the psychologist wrote for the patient', (tester) async {
    final account = AccountProvider(_api((r) => r.url.path.endsWith('/me/progress/')
        ? _json({
            'sessions': {'completed': 1, 'upcoming': 0},
            'summary': {'text': 'You are sleeping better.', 'psychologist': {'id': 7, 'full_name': 'Dr. Sara Ahmed'}, 'updated_at': '2026-12-20T10:00:00Z'},
            'mood': {},
          })
        : _json({'results': [], 'next': null})));
    await tester.pumpWidget(ChangeNotifierProvider.value(value: account, child: const MaterialApp(home: PastSessionsScreen())));
    await tester.pumpAndSettle();
    expect(find.text('You are sleeping better.'), findsOneWidget);
    expect(find.textContaining('Dr. Sara Ahmed'), findsOneWidget);
  });

  testWidgets('Reporting a psychologist sends the reason to the admins', (tester) async {
    tester.view.physicalSize = const Size(400, 1400);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    Map<String, dynamic>? sent;
    final api = _api((r) {
      expect(r.url.path, endsWith('/moderation/reports/'));
      sent = jsonDecode(r.body) as Map<String, dynamic>;
      return _json({'id': 1}, 201);
    });
    await tester.pumpWidget(MaterialApp(
      home: Scaffold(body: Builder(builder: (context) => TextButton(onPressed: () => showReportPsychologist(context, psychologistId: 7, api: api), child: const Text('Open')))),
    ));
    await tester.tap(find.text('Open'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Send report'));
    await tester.pumpAndSettle();
    expect(sent, isNull);
    expect(find.text('Choose a reason.'), findsOneWidget);

    await tester.tap(find.text('Unprofessional conduct'));
    await tester.pump();
    await tester.tap(find.text('Send report'));
    await tester.pumpAndSettle();
    expect(sent, {'psychologist': 7, 'reason': 'unprofessional_conduct'});
    expect(find.text('Report sent. Our team will review it.'), findsOneWidget);
  });

  testWidgets('Home does not say "None booked" while sessions load', (tester) async {
    final hold = Completer<void>();
    final therapy = TherapyProvider(_api((r) async {
      await hold.future;
      return _json({'results': [], 'next': null});
    }));
    await tester.pumpWidget(ChangeNotifierProvider.value(
      value: therapy,
      child: MaterialApp(home: Scaffold(body: Consumer<TherapyProvider>(builder: (_, t, __) => AppointmentCard(session: t.upcomingSession, loading: t.loadingSessions)))),
    ));
    final loading = therapy.load();
    await tester.pump();
    expect(find.text('None booked'), findsNothing);
    hold.complete();
    await tester.runAsync(() => loading);
    await tester.pump();
    expect(find.text('None booked'), findsOneWidget);
  });
}
