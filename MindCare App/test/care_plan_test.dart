import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:provider/provider.dart';

import 'package:mindcare_mobile/core/services/api_client.dart';
import 'package:mindcare_mobile/core/services/care_plan_api.dart';
import 'package:mindcare_mobile/core/services/wellness_api.dart';
import 'package:mindcare_mobile/models/care_plan_data.dart';
import 'package:mindcare_mobile/providers/care_plan_provider.dart';
import 'package:mindcare_mobile/providers/notifications_provider.dart';
import 'package:mindcare_mobile/providers/wellness_provider.dart';
import 'package:mindcare_mobile/screens/care/your_program_screen.dart';
import 'package:mindcare_mobile/screens/notifications/notifications_screen.dart';
import 'package:mindcare_mobile/screens/wellness/wellness_detail_screen.dart';
import 'package:mindcare_mobile/widgets/care/care_plan_widgets.dart';

class _MemoryTokens implements TokenStore {
  @override
  Future<String?> access() async => 'a';
  @override
  Future<String?> refresh() async => 'r';
  @override
  Future<void> save({required String access, String? refresh}) async {}
  @override
  Future<void> clear() async {}
}

http.Response _json(Object? body, [int status = 200]) =>
    http.Response.bytes(utf8.encode(jsonEncode(body)), status, headers: {'content-type': 'application/json'});

const _adh = {'7': 60, '30': 60, '90': 60};

Map<String, dynamic> _task(int id, String title,
        {String frequency = 'daily', bool doneToday = false, bool? isDone, String status = 'active', String? startDate, Map<String, dynamic>? content}) =>
    {
      'id': id,
      'title': title,
      'instructions': 'Instructions for $title',
      'frequency': frequency,
      'times_per_week': frequency == 'weekly' ? 4 : null,
      'start_date': startDate,
      'end_date': null,
      'status': status,
      'created_at': '2026-11-01T10:00:00Z',
      'updated_at': '2026-11-01T10:00:00Z',
      'done_today': doneToday,
      'last_completed_on': null,
      'is_done': isDone,
      'adherence': frequency == 'once' ? {'7': null, '30': null, '90': null} : _adh,
      'content': content,
    };

const _available = {'id': 7, 'is_available': true, 'kind': 'practice', 'category': 'stress_reduction', 'title': 'Box breathing', 'duration_minutes': 3, 'message': null};
const _hidden = {
  'id': 9,
  'is_available': false,
  'kind': null,
  'category': null,
  'title': null,
  'duration_minutes': null,
  'message': 'This resource is no longer available.',
};

/// A fake backend with the shapes from docs/handoff/care-plan-journal.md.
class _FakeBackend {
  bool canTrack = true;
  bool noPlans = false;
  int? failAll; // status for every request
  int? failComplete;
  String failMessage = '';
  final requests = <String>[];
  final bodies = <Map<String, dynamic>>[];
  final done = <int>{};

  Map<String, dynamic> get plan => {
        'id': 3,
        'version': 5,
        'created_at': '2026-11-01T10:00:00Z',
        'updated_at': '2026-11-20T10:00:00Z',
        'can_track': canTrack,
        'today': '2026-11-19',
        'psychologist': {'id': 1, 'name': 'Dr. Sara Ahmed'},
        'adherence': _adh,
        'goals': [
          {
            'id': 12,
            'title': 'Sleep better before exams',
            'description': 'Build a steady evening routine.',
            'category': 'sleep',
            'target_date': '2027-01-18',
            'status': 'active',
            'adherence': _adh,
            'tasks': [
              _task(30, 'Keep a sleep diary', doneToday: done.contains(30)),
              _task(31, 'Wind down with breathing', frequency: 'weekly', content: _available, doneToday: done.contains(31)),
              _task(32, 'Read the sleep article', frequency: 'once', isDone: done.contains(32), content: _hidden),
              _task(33, 'Old task', status: 'archived'),
              _task(34, 'Starts next month', startDate: '2026-12-19'),
            ],
          },
          {
            'id': 13,
            'title': 'Walk more',
            'description': '',
            'category': 'exercise',
            'target_date': null,
            'status': 'achieved',
            'adherence': {'7': null, '30': null, '90': null},
            'tasks': [_task(40, 'Walk 20 minutes')],
          },
        ],
      };

  MockClient get client => MockClient((req) async {
        await Future<void>.delayed(const Duration(milliseconds: 50)); // so skeletons show
        final path = req.url.path.replaceFirst(RegExp(r'^.*/api/v1'), '');
        requests.add('${req.method} $path');
        if (failAll != null) return _json({'detail': 'Nope.'}, failAll!);
        if (path == '/recommendations/care-plans/') {
          if (noPlans) return _json([]);
          return _json([
            {'id': 3, 'psychologist': {'id': 1, 'name': 'Dr. Sara Ahmed'}, 'can_track': canTrack, 'active_goals': 1, 'updated_at': '2026-11-20T10:00:00Z'},
            {'id': 2, 'psychologist': {'id': 4, 'name': 'Dr. Omar Khan'}, 'can_track': false, 'active_goals': 0, 'updated_at': '2026-06-01T10:00:00Z'},
          ]);
        }
        if (path == '/notifications/') {
          return _json({
            'results': [
              {'id': 1, 'type': 'care_plan_updated', 'title': 'Care plan updated', 'body': '', 'target_type': 'care_plan', 'target_id': 3, 'created_at': '2026-11-19T10:00:00Z', 'read_at': '2026-11-19T10:00:00Z'},
            ],
          });
        }
        if (path == '/recommendations/care-plans/3/') return _json(plan);
        if (path == '/recommendations/care-plans/3/completions/') {
          return _json([
            for (final id in done) {'id': 500 + id, 'task': id, 'goal': 12, 'local_date': '2026-11-19', 'note': '', 'difficulty': null, 'created_at': '2026-11-19T10:00:00Z'},
            {'id': 9, 'task': 30, 'goal': 12, 'local_date': '2026-11-18', 'note': '', 'difficulty': null, 'created_at': '2026-11-18T10:00:00Z'},
          ]);
        }
        final undo = RegExp(r'^/recommendations/care-plans/3/tasks/(\d+)/completions/5\d+/$').firstMatch(path);
        if (undo != null && req.method == 'DELETE') {
          done.remove(int.parse(undo.group(1)!));
          return http.Response('', 204);
        }
        final complete = RegExp(r'^/recommendations/care-plans/3/tasks/(\d+)/completions/$').firstMatch(path);
        if (complete != null && req.method == 'POST') {
          if (failComplete != null) return _json({'detail': failMessage}, failComplete!);
          final body = jsonDecode(req.body) as Map<String, dynamic>;
          bodies.add(body);
          final id = int.parse(complete.group(1)!);
          if (body['local_date'] == null) done.add(id);
          return _json({'id': 1, 'task': id, 'goal': 12, 'local_date': body['local_date'] ?? '2026-11-19', 'note': body['note'] ?? '', 'difficulty': body['difficulty'], 'created_at': '2026-11-19T10:00:00Z'}, 201);
        }
        return _json({'detail': 'Not found.'}, 404);
      });
}

Widget _wrap(_FakeBackend b, {Widget child = const YourProgramScreen()}) {
  final api = ApiClient(client: b.client, tokens: _MemoryTokens());
  return MultiProvider(
    providers: [
      ChangeNotifierProvider(create: (_) => CarePlanProvider(CarePlanApi(api))),
      ChangeNotifierProvider(create: (_) => WellnessProvider(WellnessApi(api))),
    ],
    child: MaterialApp(home: child),
  );
}

void _bigScreen(WidgetTester tester) {
  tester.view.physicalSize = const Size(1500, 5000);
  tester.view.devicePixelRatio = 3;
  addTearDown(tester.view.reset);
}

void main() {
  test('plan parsing: today skips archived, future and closed-goal tasks; content shapes', () {
    final plan = CarePlan.fromJson(_FakeBackend().plan);
    expect(plan.todaysTasks.map((t) => t.id), [30, 31, 32]);
    expect(plan.yesterdayKey, '2026-11-18');
    final tasks = plan.goals.first.tasks;
    expect(tasks[0].content, isNull);
    expect(tasks[1].content!.isAvailable, isTrue);
    expect(tasks[1].scheduleLabel, '4× a week');
    expect(tasks[2].content!.isAvailable, isFalse);
    expect(tasks[2].isOneOff, isTrue);
    expect(plan.psychologist.initials, 'SA');
  });

  testWidgets('shows a skeleton, then today, goals and the linked library item', (tester) async {
    _bigScreen(tester);
    await tester.pumpWidget(_wrap(_FakeBackend()));
    await tester.pump();
    expect(find.byType(CarePlanSkeleton), findsOneWidget);
    expect(find.byType(CircularProgressIndicator), findsNothing);
    await tester.pumpAndSettle();

    expect(find.text('Set by Dr. Sara Ahmed'), findsOneWidget);
    expect(find.text('0 of 3 done'), findsOneWidget);
    expect(find.text('Only Dr. Sara Ahmed can change your plan.'), findsOneWidget);
    await tester.tap(find.byIcon(Icons.more_horiz));
    await tester.pumpAndSettle();
    expect(find.text('Share with someone'), findsOneWidget);
    expect(find.textContaining('Request a change'), findsOneWidget);
    await tester.tapAt(const Offset(10, 10));
    await tester.pumpAndSettle();
    expect(find.byType(CareTaskTile), findsNWidgets(3));
    expect(find.text('Old task'), findsNothing);
    expect(find.text('Sleep better before exams'), findsOneWidget);
    expect(find.text('Achieved'), findsOneWidget);
    expect(find.text('This resource is no longer available.'), findsWidgets);

    await tester.tap(find.text('Box breathing').first);
    await tester.pumpAndSettle();
    expect(find.byType(WellnessDetailScreen), findsOneWidget);
  });

  testWidgets('mark done sends yesterday, note and difficulty, then reloads', (tester) async {
    _bigScreen(tester);
    final b = _FakeBackend();
    await tester.pumpWidget(_wrap(b));
    await tester.pumpAndSettle();

    await tester.tap(find.byKey(const ValueKey('done-30')));
    await tester.pumpAndSettle();
    expect(find.text('Your psychologist can read this'), findsOneWidget);

    await tester.enterText(find.byKey(const ValueKey('note')), 'short');
    await tester.tap(find.byKey(const ValueKey('save-done')));
    await tester.pumpAndSettle();
    expect(find.text('Note must be between 10 and 500 characters.'), findsOneWidget);
    expect(b.bodies, isEmpty);

    await tester.enterText(find.byKey(const ValueKey('note')), 'Fell asleep faster tonight.');
    await tester.tap(find.byKey(const ValueKey('yesterday')));
    await tester.tap(find.byKey(const ValueKey('difficulty-2')));
    await tester.tap(find.byKey(const ValueKey('save-done')));
    await tester.pumpAndSettle();
    expect(b.bodies.single, {'local_date': '2026-11-18', 'note': 'Fell asleep faster tonight.', 'difficulty': 2});
    expect(find.byType(MarkDoneSheet), findsNothing);

    await tester.tap(find.byKey(const ValueKey('done-31')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('save-done')));
    await tester.pumpAndSettle();
    expect(b.bodies.last, isEmpty);
    expect(find.text('1 of 3 done'), findsOneWidget);
    expect(b.requests.where((r) => r == 'GET /recommendations/care-plans/3/').length, 3);
  });

  testWidgets("today's tick can be undone after confirming", (tester) async {
    _bigScreen(tester);
    final b = _FakeBackend()..done.add(30);
    await tester.pumpWidget(_wrap(b));
    await tester.pumpAndSettle();
    expect(find.text('1 of 3 done'), findsOneWidget);

    await tester.tap(find.byKey(const ValueKey('done-30')));
    await tester.pumpAndSettle();
    expect(b.requests.where((r) => r.startsWith('DELETE')), isEmpty);
    await tester.tap(find.text('Undo'));
    await tester.pumpAndSettle();
    expect(b.requests, contains('DELETE /recommendations/care-plans/3/tasks/30/completions/530/'));
    expect(find.text('0 of 3 done'), findsOneWidget);
  });

  testWidgets('a care_plan_updated notification opens the plan', (tester) async {
    _bigScreen(tester);
    final api = ApiClient(client: _FakeBackend().client, tokens: _MemoryTokens());
    await tester.pumpWidget(MultiProvider(
      providers: [
        ChangeNotifierProvider(create: (_) => CarePlanProvider(CarePlanApi(api))),
        ChangeNotifierProvider(create: (_) => NotificationsProvider(api)),
      ],
      child: const MaterialApp(home: NotificationsScreen()),
    ));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Care plan updated'));
    await tester.pumpAndSettle();
    expect(find.text('Set by Dr. Sara Ahmed'), findsOneWidget);
  });

  testWidgets('a backend refusal shows its message in the sheet', (tester) async {
    _bigScreen(tester);
    final b = _FakeBackend()
      ..failComplete = 400
      ..failMessage = "You've already marked this task done for that day.";
    await tester.pumpWidget(_wrap(b));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('done-30')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('save-done')));
    await tester.pumpAndSettle();
    expect(find.text("You've already marked this task done for that day."), findsOneWidget);
    expect(find.byType(MarkDoneSheet), findsOneWidget);
  });

  testWidgets('a read-only plan has the banner and no tappable checkboxes', (tester) async {
    _bigScreen(tester);
    final b = _FakeBackend()..canTrack = false;
    await tester.pumpWidget(_wrap(b));
    await tester.pumpAndSettle();
    expect(find.textContaining('read-only because care with Dr. Sara Ahmed'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('done-30')));
    await tester.pumpAndSettle();
    expect(find.byType(MarkDoneSheet), findsNothing);
  });

  testWidgets('other care plans can be opened from the list', (tester) async {
    _bigScreen(tester);
    await tester.pumpWidget(_wrap(_FakeBackend()));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Other care plans →'));
    await tester.pumpAndSettle();
    expect(find.text('Dr. Omar Khan'), findsOneWidget);
    expect(find.text('0 active goals · read-only'), findsOneWidget);
  });

  testWidgets('no plans shows the empty state', (tester) async {
    _bigScreen(tester);
    await tester.pumpWidget(_wrap(_FakeBackend()..noPlans = true));
    await tester.pumpAndSettle();
    expect(find.text('No care plan yet'), findsOneWidget);
    expect(find.byIcon(Icons.more_horiz), findsNothing);
  });

  for (final c in [
    (401, 'Please sign in again'),
    (403, 'Nope.'),
    (429, 'Too many attempts. Please wait a minute and try again.'),
  ]) {
    testWidgets('a ${c.$1} shows "${c.$2}"', (tester) async {
      _bigScreen(tester);
      await tester.pumpWidget(_wrap(_FakeBackend()..failAll = c.$1));
      await tester.pumpAndSettle();
      expect(find.text(c.$2), findsOneWidget);
    });
  }

  testWidgets('an unknown plan id opens the preferred plan', (tester) async {
    _bigScreen(tester);
    await tester.pumpWidget(_wrap(_FakeBackend(), child: const YourProgramScreen(planId: 99)));
    await tester.pumpAndSettle();
    expect(find.text('Set by Dr. Sara Ahmed'), findsOneWidget);
  });

  test('a missing plan says it is no longer available', () async {
    final p = CarePlanProvider(CarePlanApi(ApiClient(client: _FakeBackend().client, tokens: _MemoryTokens())));
    await p.open(99);
    expect(p.plan.error, 'This care plan is no longer available.');
  });
}
