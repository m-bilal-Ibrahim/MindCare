import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:provider/provider.dart';

import 'package:mindcare_mobile/core/services/api_client.dart';
import 'package:mindcare_mobile/core/services/profile_api.dart';
import 'package:mindcare_mobile/providers/checkin_provider.dart';
import 'package:mindcare_mobile/providers/onboarding_provider.dart';
import 'package:mindcare_mobile/providers/profile_provider.dart';
import 'package:mindcare_mobile/screens/onboarding/your_story_screen.dart';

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
  test('each mood word is saved as the value the backend gives that word', () {
    // apps/journals/models.py: Mood
    const backend = {'Very low': 1, 'Low': 2, 'Okay': 3, 'Good': 4, 'Great': 5};
    expect({for (final m in CheckinProvider.dailyMoods) m.label: CheckinProvider.moodValue(m.id)}, backend);
  });

  /// Fills in sign-up step 3 and presses Finish. [saves] collects the
  /// histories sent; the first [failures] of them are refused.
  Future<void> finish(WidgetTester tester, List<Map<String, dynamic>> saves, Future<void> Function() answer, {int failures = 0}) async {
    tester.view.physicalSize = const Size(1500, 4200);
    tester.view.devicePixelRatio = 3;
    addTearDown(tester.view.reset);
    final client = MockClient((req) async {
      final path = req.url.path;
      if (path.contains('history')) {
        saves.add(jsonDecode(req.body) as Map<String, dynamic>);
        return saves.length <= failures ? http.Response('{"detail": "The server is busy."}', 503) : http.Response('{}', 200);
      }
      return http.Response(path.contains('specializations') ? '[{"slug": "sleep-issues", "code": "sleep-issues", "name": "Sleep issues"}]' : '{}', 200);
    });
    final api = ApiClient(client: client, tokens: _Tokens());
    await tester.pumpWidget(MultiProvider(
      providers: [
        ChangeNotifierProvider(create: (_) => OnboardingProvider()),
        ChangeNotifierProvider(create: (_) => ProfileProvider(ProfileApi(api))),
      ],
      child: MaterialApp(home: const YourStoryScreen(), routes: {'/home': (_) => const Text('HOME')}),
    ));
    await tester.pumpAndSettle();
    await answer();
    await tester.pumpAndSettle();
    await tester.tap(find.text('Finish setup'));
    await tester.pumpAndSettle();
  }

  testWidgets('skipping every question saves nothing', (tester) async {
    final saves = <Map<String, dynamic>>[];
    await finish(tester, saves, () async {});
    expect(saves, isEmpty);
    expect(find.text('HOME'), findsOneWidget);
  });

  testWidgets('sign-up saves the whole history, skipped questions stay unanswered', (tester) async {
    final saves = <Map<String, dynamic>>[];
    await finish(tester, saves, () async {
      await tester.tap(find.text('Never'));
      await tester.tap(find.text('Yes').first); // diagnosed before
      await tester.tap(find.text('Sleep issues'));
      await tester.enterText(find.byType(TextField), 'I sleep badly before exams.');
    });
    expect(saves.single, {
      'concerns': ['sleep-issues'],
      'previous_diagnosis': 'yes',
      'current_medication': null,
      'previous_therapy': 'no',
      'notes': 'I sleep badly before exams.',
    });
    expect(find.text('HOME'), findsOneWidget);
  });

  testWidgets('a failed save keeps the answers on the page to try again', (tester) async {
    final saves = <Map<String, dynamic>>[];
    await finish(tester, saves, () => tester.tap(find.text('Never')), failures: 1);
    expect(find.text('HOME'), findsNothing);
    expect(find.textContaining("Your answers weren't saved."), findsOneWidget);
    expect(find.text('Continue without saving'), findsOneWidget);

    await tester.tap(find.text('Try again'));
    await tester.pumpAndSettle();
    expect(saves.last['previous_therapy'], 'no');
    expect(find.text('HOME'), findsOneWidget);
  });
}
