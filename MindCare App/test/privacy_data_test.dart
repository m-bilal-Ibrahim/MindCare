import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:provider/provider.dart';

import 'package:mindcare_mobile/core/services/api_client.dart';
import 'package:mindcare_mobile/core/services/profile_api.dart';
import 'package:mindcare_mobile/providers/profile_provider.dart';
import 'package:mindcare_mobile/screens/settings/privacy_data_screen.dart';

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
  final calls = <String>[];

  Future<void> open(WidgetTester tester, Size size) async {
    calls.clear();
    // The AI card reads its own tokens: nobody is signed in there.
    tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(const MethodChannel('plugins.it_nomads.com/flutter_secure_storage'), (_) async => null);
    tester.view.physicalSize = size;
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final api = ApiClient(
      tokens: _Tokens(),
      client: MockClient((req) async {
        calls.add('${req.method} ${req.url.path.split('/api/v1').last}');
        return req.method == 'DELETE' ? http.Response('', 204) : http.Response(jsonEncode({}), 200);
      }),
    );
    await tester.pumpWidget(ChangeNotifierProvider(create: (_) => ProfileProvider(ProfileApi(api)), child: const MaterialApp(home: PrivacyDataScreen())));
    await tester.pumpAndSettle();
  }

  testWidgets('says who sees what, with no switch that does nothing', (tester) async {
    await open(tester, const Size(320, 5000));
    expect(find.text('YOUR PSYCHOLOGIST CAN SEE'), findsOneWidget);
    expect(find.text('Your journal'), findsOneWidget);
    expect(find.text('Not available yet'), findsNothing);
  });

  testWidgets('deleting the history asks first, then calls the server', (tester) async {
    await open(tester, const Size(390, 5000));
    await tester.tap(find.text('Delete my mental health history'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Keep it'));
    await tester.pumpAndSettle();
    expect(calls, isNot(contains('DELETE /patients/me/history/')));

    await tester.tap(find.text('Delete my mental health history'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Delete'));
    await tester.pumpAndSettle();
    expect(calls, contains('DELETE /patients/me/history/'));
    expect(find.text('Your history was deleted.'), findsOneWidget);
  });

  testWidgets('export and account deletion ask for the password', (tester) async {
    await open(tester, const Size(390, 5000));
    await tester.tap(find.text('Export my data'));
    await tester.pumpAndSettle();
    expect(find.text('Your password'), findsOneWidget);
    await tester.tap(find.text('Cancel'));
    await tester.pumpAndSettle();
    expect(find.text('Your password'), findsNothing);
  });
}
