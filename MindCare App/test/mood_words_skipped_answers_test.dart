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

  /// Runs sign-up step 3 and returns the saved history, null if none was sent.
  Future<Map<String, dynamic>?> finish(WidgetTester tester, Future<void> Function() answer) async {
    tester.view.physicalSize = const Size(1500, 4200);
    tester.view.devicePixelRatio = 3;
    addTearDown(tester.view.reset);
    Map<String, dynamic>? saved;
    final client = MockClient((req) async {
      final history = req.url.path.contains('history');
      if (history && req.method != 'GET') saved = jsonDecode(req.body) as Map<String, dynamic>;
      return http.Response(history || req.url.path.contains('patients/me') ? '{}' : '[]', 200);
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
    expect(find.text('HOME'), findsOneWidget);
    return saved;
  }

  testWidgets('skipping every question saves nothing', (tester) async {
    expect(await finish(tester, () async {}), isNull);
  });

  testWidgets('a skipped medication question stays unanswered', (tester) async {
    final saved = await finish(tester, () => tester.tap(find.text('Never')));
    expect(saved!['previous_therapy'], 'no');
    expect(saved['current_medication'], isNull);
  });

  testWidgets('a skipped therapy question stays unanswered', (tester) async {
    final saved = await finish(tester, () => tester.tap(find.byType(Switch)));
    expect(saved!['current_medication'], 'yes');
    expect(saved['previous_therapy'], isNull);
  });
}
