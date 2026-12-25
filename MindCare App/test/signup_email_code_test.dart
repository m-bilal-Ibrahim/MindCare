import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:provider/provider.dart';

import 'package:mindcare_mobile/core/services/api_client.dart';
import 'package:mindcare_mobile/core/services/auth_api.dart';
import 'package:mindcare_mobile/core/services/profile_api.dart';
import 'package:mindcare_mobile/providers/onboarding_provider.dart';
import 'package:mindcare_mobile/providers/profile_provider.dart';
import 'package:mindcare_mobile/providers/user_session_provider.dart';
import 'package:mindcare_mobile/screens/onboarding/feeling_checkin_screen.dart';
import 'package:mindcare_mobile/screens/onboarding/sign_up_screen.dart';

http.Response _json(Object body, [int status = 200]) =>
    http.Response(jsonEncode(body), status, headers: {'content-type': 'application/json'});

String _jwt() {
  String part(Map<String, dynamic> m) => base64Url.encode(utf8.encode(jsonEncode(m))).replaceAll('=', '');
  return '${part({'alg': 'HS256'})}.${part({'role': 'patient'})}.sig';
}

class _Tokens implements TokenStore {
  @override
  Future<String?> access() async => 'access';
  @override
  Future<String?> refresh() async => 'refresh';
  @override
  Future<void> save({required String access, String? refresh}) async {}
  @override
  Future<void> clear() async {}
}

/// Fake backend for the email-code contract (MindCare Web/docs/signup-email-code-api-contract.md).
class _Backend {
  bool codesOn = true;
  bool rejectRegisterCode = false;
  final calls = <String>[];
  final bodies = <String, Map<String, dynamic>>{};

  MockClient get client => MockClient((req) async {
        final path = req.url.path.replaceFirst(RegExp(r'^.*/api/v1'), '');
        calls.add(path);
        final body = req.body.isEmpty ? <String, dynamic>{} : jsonDecode(req.body) as Map<String, dynamic>;
        bodies[path] = body;
        switch (path) {
          case '/accounts/register/email-code/':
            return codesOn ? _json({'detail': 'We sent a code to your email.', 'resend_in': 60}) : _json({'detail': 'Not found.'}, 404);
          case '/accounts/register/email-code/verify/':
            if (!codesOn) return _json({'detail': 'Not found.'}, 404);
            return body['code'] == '123456' ? _json({'verified': true}) : _json({'code': ['That code is wrong or has expired.']}, 400);
          case '/accounts/register/':
            if (rejectRegisterCode) return _json({'email_code': ['Verify your email again.']}, 400);
            return _json({'id': 1}, 201);
          case '/accounts/login/':
            return _json({'access': _jwt(), 'refresh': 'r'});
        }
        return _json({'detail': 'Not found.'}, 404);
      });
}

void main() {
  late _Backend backend;
  final original = AuthApi.instance;

  setUp(() {
    backend = _Backend();
    AuthApi.instance = AuthApi.withClient(backend.client);
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(
      const MethodChannel('plugins.it_nomads.com/flutter_secure_storage'),
      (call) async => null,
    );
    // The device timezone plugin has no platform side in tests.
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(
      const MethodChannel('flutter_timezone'),
      (call) async => 'Asia/Karachi',
    );
  });
  tearDown(() => AuthApi.instance = original);

  Future<void> openAndFill(WidgetTester tester) async {
    tester.view.physicalSize = const Size(1200, 4200);
    tester.view.devicePixelRatio = 3;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(MultiProvider(
      providers: [
        ChangeNotifierProvider(create: (_) => OnboardingProvider()),
        ChangeNotifierProvider(create: (_) => UserSessionProvider()),
        ChangeNotifierProvider(create: (_) => ProfileProvider(ProfileApi(ApiClient(client: backend.client, tokens: _Tokens())))),
      ],
      child: const MaterialApp(home: SignUpScreen()),
    ));
    await tester.pumpAndSettle();
    await tester.enterText(find.widgetWithText(TextFormField, 'Your full name'), 'Ayesha Khan');
    await tester.enterText(find.widgetWithText(TextFormField, 'you@example.com'), 'ayesha@example.com');
    await tester.enterText(find.widgetWithText(TextFormField, 'Create a password'), 'Calm!Mind9');
    await tester.enterText(find.widgetWithText(TextFormField, 'Re-enter your password'), 'Calm!Mind9');
    await tester.tap(find.text('I confirm I am 18 or older'));
    await tester.pumpAndSettle();
  }

  Future<void> tapContinue(WidgetTester tester, [String label = 'Continue']) async {
    await tester.tap(find.text(label));
    await tester.pumpAndSettle();
  }

  testWidgets('Continue sends a code; the right 6 digits verify and create the account with it', (tester) async {
    await openAndFill(tester);
    await tapContinue(tester);

    expect(backend.bodies['/accounts/register/email-code/'], {'email': 'ayesha@example.com', 'role': 'patient'});
    expect(find.text('Check your email'), findsOneWidget);
    expect(find.text('Resend code in 0:60'), findsOneWidget);
    expect(backend.calls, isNot(contains('/accounts/register/')));

    await tester.enterText(find.byKey(const ValueKey('otp-field')), '123456');
    await tester.pumpAndSettle();

    expect(backend.bodies['/accounts/register/email-code/verify/'], {'email': 'ayesha@example.com', 'code': '123456'});
    expect(backend.bodies['/accounts/register/']!['email_code'], '123456');
    // Signed in, then the gender picked here goes to the profile.
    expect(backend.calls.sublist(backend.calls.length - 2), ['/accounts/login/', '/patients/me/']);
    expect(backend.bodies['/patients/me/'], {'gender': 'female'});
    expect(find.byType(FeelingCheckinScreen), findsOneWidget);
  });

  testWidgets('a wrong code shows the message and creates nothing', (tester) async {
    await openAndFill(tester);
    await tapContinue(tester);
    await tester.enterText(find.byKey(const ValueKey('otp-field')), '000000');
    await tester.pumpAndSettle();

    expect(find.text('That code is wrong or has expired.'), findsOneWidget);
    expect(backend.calls, isNot(contains('/accounts/register/')));

    await tapContinue(tester);
    expect(find.text('Enter the 6-digit code from the email.'), findsOneWidget);
  });

  testWidgets('"Use a different email" closes the code boxes', (tester) async {
    await openAndFill(tester);
    await tapContinue(tester);
    await tester.tap(find.text('Use a different email'));
    await tester.pumpAndSettle();
    expect(find.text('Check your email'), findsNothing);
  });

  testWidgets('without the code endpoints (404) sign-up works as before', (tester) async {
    backend.codesOn = false;
    await openAndFill(tester);
    await tapContinue(tester);

    expect(backend.bodies['/accounts/register/']!.containsKey('email_code'), isFalse);
    expect(find.byType(FeelingCheckinScreen), findsOneWidget);
  });

  testWidgets('a code the backend no longer accepts asks for a new one', (tester) async {
    backend.rejectRegisterCode = true;
    await openAndFill(tester);
    await tapContinue(tester);
    await tester.enterText(find.byKey(const ValueKey('otp-field')), '123456');
    await tester.pumpAndSettle();

    expect(find.text('Verify your email again.'), findsOneWidget);
    expect(find.text('Check your email'), findsNothing);
    expect(find.text('Continue'), findsOneWidget); // next tap sends a new code
  });
}
