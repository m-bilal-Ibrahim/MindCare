import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:provider/provider.dart';

import 'package:mindcare_mobile/core/services/api_client.dart';
import 'package:mindcare_mobile/core/services/auth_api.dart';
import 'package:mindcare_mobile/main.dart';
import 'package:mindcare_mobile/models/onboarding_data.dart';
import 'package:mindcare_mobile/models/profile_data.dart';
import 'package:mindcare_mobile/providers/checkin_provider.dart';
import 'package:mindcare_mobile/screens/auth/forgot_password_screen.dart';
import 'package:mindcare_mobile/screens/home/home_shell.dart';
import 'package:mindcare_mobile/screens/onboarding/welcome_screen.dart';
import 'package:mindcare_mobile/screens/settings/notification_settings_screen.dart';
import 'package:mindcare_mobile/widgets/home/mood_selector.dart';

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

http.Response _json(Object body, [int status = 200]) => http.Response(jsonEncode(body), status, headers: {'content-type': 'application/json'});

/// The phone's secure storage, in memory.
Map<String, String> _storage(WidgetTester tester, [Map<String, String> initial = const {}]) {
  final store = {...initial};
  tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(const MethodChannel('plugins.it_nomads.com/flutter_secure_storage'), (call) async {
    final args = (call.arguments as Map?) ?? {};
    switch (call.method) {
      case 'write':
        store[args['key'] as String] = args['value'] as String;
      case 'read':
        return store[args['key']];
      case 'deleteAll':
        store.clear();
    }
    return null;
  });
  return store;
}

void main() {
  group('forgot password', () {
    final original = AuthApi.instance;
    tearDown(() => AuthApi.instance = original);

    testWidgets('emails a code, reports a bad one, then changes the password and signs this phone out', (tester) async {
      tester.view.physicalSize = const Size(1200, 2700);
      tester.view.devicePixelRatio = 3;
      addTearDown(tester.view.reset);
      final store = _storage(tester, {'refresh_token': 'old'});
      final calls = <(String, Map<String, dynamic>)>[];
      AuthApi.instance = AuthApi.withClient(MockClient((req) async {
        final body = jsonDecode(req.body) as Map<String, dynamic>;
        calls.add((req.url.path.split('/api/v1').last, body));
        if (!req.url.path.endsWith('/confirm/')) return _json({'detail': "If an account exists, we've sent a code."});
        return body['code'] == '123456'
            ? _json({'detail': 'Your password was changed. Sign in again.'})
            : _json({'code': ['That code is wrong or has expired. Request a new one.']}, 400);
      }));
      await tester.pumpWidget(MaterialApp(
        home: Scaffold(
          body: Builder(
            builder: (c) => TextButton(
              onPressed: () => Navigator.of(c).push(MaterialPageRoute(builder: (_) => const ForgotPasswordScreen())),
              child: const Text('open'),
            ),
          ),
        ),
      ));
      await tester.tap(find.text('open'));
      await tester.pumpAndSettle();

      await tester.enterText(find.byKey(const ValueKey('email')), 'sara@example.com');
      await tester.tap(find.text('Send code'));
      await tester.pumpAndSettle();
      expect(calls.single.$1, '/accounts/password/reset/');
      expect(calls.single.$2, {'email': 'sara@example.com'});
      expect(find.text("If an account exists, we've sent a code."), findsOneWidget);
      expect(find.text('Please enter a password'), findsNothing);

      await tester.enterText(find.byKey(const ValueKey('otp-field')), '000000');
      await tester.enterText(find.byKey(const ValueKey('new-password')), 'Calm!Mind9');
      await tester.enterText(find.byKey(const ValueKey('confirm-password')), 'Calm!Mind8');
      await tester.tap(find.text('Change password'));
      await tester.pumpAndSettle();
      expect(find.text('Passwords do not match'), findsOneWidget);
      expect(calls, hasLength(1));

      await tester.enterText(find.byKey(const ValueKey('confirm-password')), 'Calm!Mind9');
      await tester.tap(find.text('Change password'));
      await tester.pumpAndSettle();
      expect(find.text('That code is wrong or has expired. Request a new one.'), findsOneWidget);
      expect(store, isNotEmpty);

      await tester.enterText(find.byKey(const ValueKey('otp-field')), '123456');
      await tester.tap(find.text('Change password'));
      await tester.pumpAndSettle();
      expect(calls.last.$2, {'email': 'sara@example.com', 'code': '123456', 'new_password': 'Calm!Mind9'});
      expect(store, isEmpty);
      expect(find.text('open'), findsOneWidget);
    });
  });

  group('staying signed in', () {
    Future<void> launch(WidgetTester tester) async {
      tester.view.physicalSize = const Size(1200, 2700);
      tester.view.devicePixelRatio = 3;
      addTearDown(tester.view.reset);
      await tester.pumpWidget(const MindCareApp());
      await tester.pump(const Duration(seconds: 5));
      await tester.pump(const Duration(milliseconds: 800));
    }

    testWidgets('no stored session opens Welcome', (tester) async {
      _storage(tester);
      await launch(tester);
      expect(find.byType(WelcomeScreen), findsOneWidget);
      await tester.pumpWidget(const SizedBox());
      await tester.pump(const Duration(seconds: 5));
    });

    testWidgets('a stored session opens Home', (tester) async {
      _storage(tester, {'auth_token': 'a', 'refresh_token': 'r'});
      await launch(tester);
      expect(find.byType(HomeShell), findsOneWidget);
      expect(find.byType(WelcomeScreen), findsNothing);
      await tester.pumpWidget(const SizedBox());
      await tester.pump(const Duration(seconds: 100));
    });
  });

  group('sign-up answers', () {
    const options = [RefItem(code: 'anxiety', name: 'Anxiety'), RefItem(code: 'sleep-issues', name: 'Sleep issues')];

    test('skipping everything saves nothing', () => expect(OnboardingData().toHistory(options), isNull));

    test('an unanswered question stays unanswered, never "no"', () {
      final h = (OnboardingData()..concerns = {'Anxiety'}).toHistory(options)!;
      expect(h.currentMedication, isNull);
      expect(h.previousTherapy, isNull);
      expect(h.notes, isEmpty);
    });

    test('answers map to the history, the rest goes to the notes', () {
      final h = (OnboardingData()
            ..selectedMoods = {'Low', 'Tired'}
            ..intensity = 0.7
            ..therapistHistory = 'Never'
            ..onMedication = true
            ..concerns = {'Sleep', 'Work'})
          .toHistory(options)!;
      expect(h.toJson(), {
        'concerns': ['sleep-issues'],
        'previous_diagnosis': null,
        'current_medication': 'yes',
        'previous_therapy': 'no',
        'notes': 'When I signed up I had been feeling: Low, Tired. It felt 7 out of 10 heavy. Also on my mind: Work.',
      });
    });
  });

  group('daily mood', () {
    late Map<String, dynamic>? today;
    late List<String> writes;
    late bool fail;
    late CheckinProvider provider;

    setUp(() {
      today = null;
      writes = [];
      fail = false;
      provider = CheckinProvider(ApiClient(
        tokens: _Tokens(),
        client: MockClient((req) async {
          if (req.method == 'GET') return _json({'local_date': '2026-12-27', 'check_in': today});
          if (fail) return _json({}, 500);
          final mood = (jsonDecode(req.body) as Map)['mood'];
          writes.add('${req.method} ${req.url.path.split('/journals').last} $mood');
          today = {'id': 5, 'mood': mood};
          return _json(today!, 201);
        }),
      ));
    });

    test('first choice creates today\'s check-in, a new one edits it', () async {
      expect(await provider.selectDailyMood('good'), isNull);
      expect(await provider.selectDailyMood('very_low'), isNull);
      expect(writes, ['POST /check-ins/ 4', 'PATCH /check-ins/5/ 1']);
      expect(provider.dailyMoodSaved, isTrue);
    });

    test('quick taps end on the last choice', () async {
      final first = provider.selectDailyMood('great');
      provider.selectDailyMood('low');
      await first;
      expect(today!['mood'], 2);
      expect(provider.selectedDailyMoodId, 'low');
    });

    test('a failed save says so and goes back to the saved mood', () async {
      await provider.selectDailyMood('okay');
      fail = true;
      expect(await provider.selectDailyMood('great'), isNotNull);
      expect(provider.selectedDailyMoodId, 'okay');
    });

    test('loads the mood chosen earlier today; sign-out forgets it', () async {
      today = {'id': 5, 'mood': 3};
      await provider.loadDailyMood();
      expect(provider.selectedDailyMoodId, 'okay');
      provider.reset();
      expect(provider.selectedDailyMoodId, isNull);
    });

    testWidgets('says who can see it once saved', (tester) async {
      await tester.pumpWidget(ChangeNotifierProvider.value(
        value: provider,
        child: const MaterialApp(home: Scaffold(body: MoodSelector())),
      ));
      expect(find.textContaining('Saved for today'), findsNothing);
      await tester.tap(find.text('Good'));
      await tester.pumpAndSettle();
      expect(find.textContaining('Saved for today'), findsOneWidget);
    });
  });

  testWidgets('reminder switches load, save, and go back when a save fails', (tester) async {
    var fail = false;
    final patches = <Object?>[];
    final client = MockClient((req) async {
      if (req.method == 'PATCH') {
        patches.add(jsonDecode(req.body));
        if (fail) return _json({}, 500);
      }
      return _json({'check_in_reminders': true, 'care_plan_reminders': false, 'session_reminder_emails': true});
    });
    await tester.pumpWidget(MaterialApp(home: NotificationSettingsScreen(api: ApiClient(client: client, tokens: _Tokens()))));
    await tester.pumpAndSettle();
    bool on(int i) => tester.widget<SwitchListTile>(find.byType(SwitchListTile).at(i)).value;
    expect([on(0), on(1), on(2)], [true, false, true]);

    await tester.tap(find.text('Mood check-in'));
    await tester.pumpAndSettle();
    expect(patches.single, {'check_in_reminders': false});
    expect(on(0), isFalse);

    fail = true;
    await tester.tap(find.text('Care plan'));
    await tester.pumpAndSettle();
    expect(on(1), isFalse);
  });
}
