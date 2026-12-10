import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

import 'package:mindcare_mobile/core/services/ai_consent_api.dart';
import 'package:mindcare_mobile/core/services/api_client.dart';
import 'package:mindcare_mobile/widgets/settings/ai_training_consent_card.dart';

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

const _wording = 'We may use your approved suggestions, without your name, to improve the AI.';

http.Response _json(Object body, [int status = 200]) =>
    http.Response(jsonEncode(body), status, headers: {'content-type': 'application/json'});

void main() {
  late bool saved;
  late List<Object?> puts;
  late http.Response? failPut;
  late Map<String, Object?>? getBody;

  setUp(() {
    saved = false;
    puts = [];
    failPut = null;
    getBody = null;
  });

  Future<void> open(WidgetTester tester) async {
    final client = MockClient((req) async {
      expect(req.url.path, endsWith('/api/v1/recommendations/patient/ai-training-consent/'));
      if (req.method == 'PUT') {
        final body = jsonDecode(req.body) as Map<String, dynamic>;
        puts.add(body);
        if (failPut != null) return failPut!;
        saved = body['consented'] as bool;
      } else if (getBody != null) {
        return _json(getBody!);
      }
      return _json({'consented': saved, 'wording': _wording});
    });
    await tester.pumpWidget(MaterialApp(
      home: Scaffold(body: AiTrainingConsentCard(api: AiConsentApi(ApiClient(client: client, tokens: _Tokens())))),
    ));
    await tester.pumpAndSettle();
  }

  bool isOn(WidgetTester tester) => tester.widget<Switch>(find.byType(Switch)).value;

  testWidgets('starts off, shows the wording as is, turns on and back off', (tester) async {
    await open(tester);
    expect(isOn(tester), isFalse);
    expect(find.text(_wording), findsOneWidget);
    expect(find.textContaining('Your care is the same'), findsOneWidget);
    expect(puts, isEmpty);

    await tester.tap(find.byType(Switch));
    await tester.pumpAndSettle();
    expect(isOn(tester), isTrue);

    await tester.tap(find.byType(Switch));
    await tester.pumpAndSettle();
    expect(isOn(tester), isFalse);
    expect(puts, [
      {'consented': true},
      {'consented': false},
    ]);
  });

  testWidgets('a failed save leaves the switch where it was', (tester) async {
    failPut = _json({'detail': 'Not now.'}, 400);
    await open(tester);
    await tester.tap(find.byType(Switch));
    await tester.pumpAndSettle();
    expect(isOn(tester), isFalse);
    expect(find.text('Not now.'), findsOneWidget);
  });

  testWidgets('an unexpected response shows an error, never "off"', (tester) async {
    getBody = {'wording': _wording};
    await open(tester);
    expect(find.byType(Switch), findsNothing);

    getBody = null;
    await tester.tap(find.text('Try again'));
    await tester.pumpAndSettle();
    expect(isOn(tester), isFalse);
  });
}
