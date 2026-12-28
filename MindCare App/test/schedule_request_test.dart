import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:provider/provider.dart';

import 'package:mindcare_mobile/core/services/api_client.dart';
import 'package:mindcare_mobile/core/services/wellness_api.dart';
import 'package:mindcare_mobile/models/wellness_data.dart';
import 'package:mindcare_mobile/providers/therapy_provider.dart';
import 'package:mindcare_mobile/providers/wellness_provider.dart';
import 'package:mindcare_mobile/screens/care/schedule_screen.dart';
import 'package:mindcare_mobile/screens/settings/wearables_screen.dart';
import 'package:mindcare_mobile/screens/wellness/wellness_library_screen.dart';
import 'package:mindcare_mobile/providers/settings_provider.dart';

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
  final requested = <String>[];

  ApiClient api(List<String> slots) => ApiClient(
        tokens: _Tokens(),
        client: MockClient((req) async {
          final path = req.url.path;
          Object body = {'results': []};
          if (path.endsWith('/relationships/current/')) {
            body = {
              'relationship': {'responded_at': null, 'psychologist': {'id': 7, 'full_name': 'Dr. Sara Ahmed'}},
            };
          }
          if (path.endsWith('/slots/')) body = {'bookable': true, 'fee_pkr': 2000, 'session_minutes': 50, 'upcoming_sessions': 0, 'max_upcoming_sessions': 2, 'slots': slots};
          if (req.method == 'POST') {
            requested.add((jsonDecode(req.body) as Map)['starts_at'] as String);
            body = {};
          }
          return http.Response(jsonEncode(body), 200);
        }),
      );

  Future<void> open(WidgetTester tester, List<String> slots) async {
    requested.clear();
    tester.view.physicalSize = const Size(390, 1100);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(ChangeNotifierProvider(create: (_) => TherapyProvider(api(slots)), child: const MaterialApp(home: ScheduleScreen())));
    await tester.pumpAndSettle();
  }

  testWidgets('opens on the first bookable day, with the request button always there', (tester) async {
    final day = DateTime.now().add(const Duration(days: 3));
    final slot = DateTime(day.year, day.month, day.day, 15).toUtc().toIso8601String();
    await open(tester, [slot]);
    expect(find.text('Choose a free time above'), findsOneWidget);
    expect(find.text('Request time'), findsOneWidget);

    await tester.tap(find.text('Request time')); // nothing chosen yet
    await tester.pumpAndSettle();
    expect(requested, isEmpty);
    expect(find.text('Choose a free time first.'), findsOneWidget);
    ScaffoldMessenger.of(tester.element(find.text('Request time'))).clearSnackBars();
    await tester.pumpAndSettle();

    await tester.tap(find.text('3:00 PM'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Request time'));
    await tester.pumpAndSettle();
    expect(requested, [slot]);
  });

  testWidgets('a day without times points to the next open one', (tester) async {
    final day = DateTime.now().add(const Duration(days: 2));
    await open(tester, [DateTime(day.year, day.month, day.day, 15).toUtc().toIso8601String()]);
    await tester.tap(find.text('${DateTime.now().day}').first);
    await tester.pumpAndSettle();
    expect(find.text('No open times on this day.'), findsOneWidget);
    await tester.tap(find.textContaining('the next open day'));
    await tester.pumpAndSettle();
    expect(find.text('3:00 PM'), findsOneWidget);
  });

  testWidgets('no times at all says so instead of offering a button', (tester) async {
    await open(tester, []);
    expect(find.textContaining('No open times in the next 30 days'), findsOneWidget);
    expect(find.text('Request time'), findsNothing);
  });

  testWidgets('an unpublished library says so under any filter and still offers breathing', (tester) async {
    tester.view.physicalSize = const Size(390, 1400);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(ChangeNotifierProvider(
      create: (_) => WellnessProvider(WellnessApi(api([]))),
      child: const MaterialApp(home: WellnessLibraryScreen(initialCategory: WellnessCategory.sleep)),
    ));
    await tester.pumpAndSettle();
    expect(find.text('The library is being prepared'), findsOneWidget);
    expect(find.text('Nothing matches'), findsNothing);
    expect(find.text('Box breathing'), findsOneWidget);
  });

  testWidgets('wearables shows no made-up reading and fits a small phone', (tester) async {
    tester.view.physicalSize = const Size(320, 700);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(ChangeNotifierProvider(create: (_) => SettingsProvider(), child: const MaterialApp(home: WearablesScreen())));
    await tester.pumpAndSettle();
    expect(find.text('No device paired yet.'), findsOneWidget);
    expect(find.textContaining('bpm'), findsNothing);
  });
}
