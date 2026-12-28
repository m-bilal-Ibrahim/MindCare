import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

import 'package:mindcare_mobile/core/services/api_client.dart';
import 'package:mindcare_mobile/core/services/payments_api.dart';
import 'package:mindcare_mobile/models/payment_data.dart';
import 'package:mindcare_mobile/screens/payments/manual_payment_screen.dart';
import 'package:mindcare_mobile/screens/payments/payments_screen.dart';
import 'package:mindcare_mobile/screens/payments/receipt_screen.dart';
import 'package:mindcare_mobile/screens/payments/ways_to_pay_screen.dart';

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

http.Response _json(Object? body, [int status = 200]) =>
    http.Response.bytes(utf8.encode(jsonEncode(body)), status, headers: {'content-type': 'application/json'});

const _payment = {
  'id': 12, 'invoice_number': 'MC-2026-000012', 'status': 'paid', 'amount_pkr': 3000, 'currency': 'PKR',
  'paid_at': '2026-12-03T10:00:00Z', 'refunded_at': null, 'refund_reason': '',
  'session': {'id': 40, 'starts_at': '2026-12-05T10:00:00Z', 'duration_minutes': 50, 'status': 'confirmed'},
  'psychologist': {'id': 7, 'full_name': 'Dr. Sara Ahmed'}, 'patient_name': 'Hina Raza',
};

/// A fake backend with the shapes from docs/handoff/payments.md.
class _Backend {
  final requests = <String>[];
  String status = 'pending';
  String rejection = '';
  bool switchedOff = false;
  bool? lastUploadWasMultipart;

  Map<String, dynamic> get _manual => {
        'payment_id': 13,
        'reference_code': 'MC-2026-000013',
        'amount_pkr': 3000,
        'discount_pkr': 0,
        'status': status,
        'rejection_reason': rejection,
        'methods': [
          {'id': 1, 'kind': 'jazzcash', 'kind_label': 'JazzCash', 'account_title': 'MindCare Demo', 'account_number': '0300 0000000', 'qr_url': null, 'is_demo': true},
          {'id': 2, 'kind': 'bank', 'kind_label': 'Bank transfer', 'account_title': 'MindCare Demo', 'account_number': 'PK00DEMO0000000000000000', 'qr_url': null, 'is_demo': true},
        ],
      };

  MockClient get client => MockClient((req) async {
        await Future<void>.delayed(const Duration(milliseconds: 20));
        final path = req.url.path.replaceFirst(RegExp(r'^.*/api/v1'), '');
        final key = '${req.method} $path';
        requests.add(key);
        switch (key) {
          case 'GET /payments/summary/':
            return _json({
              'sessions_completed': 1,
              'total_paid_pkr': 3000,
              'total_refunded_pkr': 0,
              'unpaid_sessions': [{'id': 41, 'starts_at': '2026-12-08T10:00:00Z', 'fee_pkr': 3000}],
            });
          case 'GET /payments/':
            return _json({'count': 1, 'next': null, 'previous': null, 'results': [_payment]});
          case 'GET /payments/instructions/':
            return _json({'enabled': true, 'methods': _manual['methods']});
          case 'GET /payments/12/':
            return _json(_payment);
          case 'POST /payments/sessions/41/manual/':
            if (switchedOff) return _json({'payment': ["Online payment isn't available right now."]}, 400);
            return _json(_manual);
          case 'POST /payments/13/proof/':
            lastUploadWasMultipart = req.headers['content-type']?.startsWith('multipart/form-data');
            status = 'awaiting_confirmation';
            rejection = '';
            return _json(_manual);
        }
        return _json({'detail': 'Not found.'}, 404);
      });
}

PaymentsApi _api(_Backend b) => PaymentsApi(ApiClient(client: b.client, tokens: _Tokens()));

void _bigScreen(WidgetTester tester) {
  tester.view.physicalSize = const Size(1500, 4200);
  tester.view.devicePixelRatio = 3;
  addTearDown(tester.view.reset);
}

void main() {
  test('amounts are whole PKR with thousands separators', () {
    expect(pkr(3000), 'PKR 3,000');
    expect(pkr(1250000), 'PKR 1,250,000');
    expect(pkr(0), 'PKR 0');
  });

  test('a failed refund reads as in progress', () {
    expect(Payment.fromJson({..._payment, 'status': 'refund_failed'}).statusLabel, 'Refund in progress');
  });

  testWidgets('Pay opens How to pay with the reference code and demo methods', (tester) async {
    _bigScreen(tester);
    final b = _Backend();
    await tester.pumpWidget(MaterialApp(home: PaymentsScreen(api: _api(b))));
    await tester.pumpAndSettle();
    expect(find.text('Dr. Sara Ahmed'), findsOneWidget);

    await tester.tap(find.text('Pay now'));
    await tester.pumpAndSettle();
    expect(b.requests, contains('POST /payments/sessions/41/manual/'));
    expect(find.text('How to pay'), findsOneWidget);
    expect(find.text('MC-2026-000013'), findsOneWidget);
    expect(find.text('0300 0000000'), findsOneWidget);
    expect(find.text('Demo, no real money'), findsOneWidget);

    // The other method's card replaces the first.
    await tester.tap(find.text('Bank transfer'));
    await tester.pumpAndSettle();
    expect(find.text('PK00DEMO0000000000000000'), findsOneWidget);
    expect(find.text('0300 0000000'), findsNothing);
  });

  testWidgets('transactions can be filtered and searched', (tester) async {
    _bigScreen(tester);
    await tester.pumpWidget(MaterialApp(home: PaymentsScreen(api: _api(_Backend()))));
    await tester.pumpAndSettle();

    await tester.tap(find.text('Refunds'));
    await tester.pumpAndSettle();
    expect(find.text('Nothing matches.'), findsOneWidget);
    await tester.tap(find.text('All'));
    await tester.tap(find.byTooltip('Search'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField), 'sara');
    await tester.pumpAndSettle();
    expect(find.text('Dr. Sara Ahmed'), findsOneWidget);
    await tester.enterText(find.byType(TextField), 'bilal');
    await tester.pumpAndSettle();
    expect(find.text('Dr. Sara Ahmed'), findsNothing);
  });

  testWidgets('Ways to pay shows a card per method', (tester) async {
    _bigScreen(tester);
    await tester.pumpWidget(MaterialApp(home: PaymentsScreen(api: _api(_Backend()))));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Methods'));
    await tester.pumpAndSettle();
    expect(find.text('JazzCash'), findsOneWidget);
    expect(find.text('Bank transfer'), findsOneWidget);
    expect(find.byTooltip('Copy number'), findsNWidgets(2));
  });

  testWidgets('sliding all the way uploads; letting go early does not', (tester) async {
    _bigScreen(tester);
    final b = _Backend();
    await tester.pumpWidget(MaterialApp(
      home: ManualPaymentScreen(sessionId: 41, api: _api(b), pickProof: () async => (bytes: List.filled(100, 1), name: 'proof.png')),
    ));
    await tester.pumpAndSettle();
    final knob = find.byIcon(Icons.keyboard_double_arrow_right_rounded);

    await tester.drag(knob, const Offset(150, 0));
    await tester.pumpAndSettle();
    expect(b.requests, isNot(contains('POST /payments/13/proof/')));

    await tester.drag(knob, const Offset(480, 0));
    await tester.pumpAndSettle();
    expect(b.requests, contains('POST /payments/13/proof/'));
    expect(find.text('Screenshot sent'), findsOneWidget);
  });

  for (final width in [320.0, 390.0]) {
    testWidgets('every payment screen fits a $width wide phone', (tester) async {
      tester.view.physicalSize = Size(width, 720);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      final b = _Backend();
      for (final screen in [
        PaymentsScreen(api: _api(b)),
        WaysToPayScreen(api: _api(b)),
        ManualPaymentScreen(sessionId: 41, api: _api(b)),
        ReceiptScreen(paymentId: 12, api: _api(b)),
      ]) {
        await tester.pumpWidget(MaterialApp(key: UniqueKey(), home: screen));
        await tester.pumpAndSettle();
        expect(tester.takeException(), isNull, reason: '$screen');
      }
    });
  }

  testWidgets('a paid session shows Paid, never before', (tester) async {
    _bigScreen(tester);
    final b = _Backend()..status = 'paid';
    await tester.pumpWidget(MaterialApp(home: ManualPaymentScreen(sessionId: 41, api: _api(b))));
    await tester.pumpAndSettle();
    expect(find.text('Paid'), findsOneWidget);
    expect(find.text('View receipt'), findsOneWidget);
  });

  testWidgets('uploading a screenshot sends multipart and shows waiting', (tester) async {
    _bigScreen(tester);
    final b = _Backend();
    await tester.pumpWidget(MaterialApp(
      home: ManualPaymentScreen(sessionId: 41, api: _api(b), pickProof: () async => (bytes: List.filled(100, 1), name: 'proof.png')),
    ));
    await tester.pumpAndSettle();

    await tester.tap(find.text('Or tap to upload the screenshot'));
    await tester.pumpAndSettle();
    expect(b.lastUploadWasMultipart, isTrue);
    // The result never says "Paid": an admin still has to confirm it.
    expect(find.text('Screenshot sent'), findsOneWidget);
    expect(find.text('Paid'), findsNothing);
    await tester.tap(find.text('Tap anywhere to close'));
    await tester.pumpAndSettle();
    expect(find.text('Waiting for confirmation'), findsOneWidget);
  });

  testWidgets('a wrong file type or a big file is stopped before upload', (tester) async {
    _bigScreen(tester);
    final b = _Backend();
    var file = (bytes: List.filled(10, 1), name: 'proof.pdf');
    await tester.pumpWidget(MaterialApp(home: ManualPaymentScreen(sessionId: 41, api: _api(b), pickProof: () async => file)));
    await tester.pumpAndSettle();

    await tester.tap(find.text('Or tap to upload the screenshot'));
    await tester.pumpAndSettle();
    expect(find.text('Choose a JPG, PNG or WEBP screenshot.'), findsOneWidget);

    file = (bytes: List.filled(5 * 1024 * 1024 + 1, 1), name: 'proof.jpg');
    await tester.tap(find.text('Or tap to upload the screenshot'));
    await tester.pumpAndSettle();
    expect(find.text('The screenshot must be 5 MB or smaller.'), findsOneWidget);
    expect(b.requests, isNot(contains('POST /payments/13/proof/')));
  });

  testWidgets('a rejected payment shows the reason in plain words and allows a new upload', (tester) async {
    _bigScreen(tester);
    final b = _Backend()..rejection = 'wrong_reference';
    await tester.pumpWidget(MaterialApp(
      home: ManualPaymentScreen(sessionId: 41, api: _api(b), pickProof: () async => (bytes: List.filled(100, 1), name: 'proof.jpg')),
    ));
    await tester.pumpAndSettle();
    expect(find.text("The reference code on the transfer doesn't match."), findsOneWidget);

    await tester.tap(find.text('Or tap to upload again'));
    await tester.pumpAndSettle();
    expect(find.text('Screenshot sent'), findsOneWidget);
  });

  testWidgets('when payments are switched off the backend message shows', (tester) async {
    _bigScreen(tester);
    final b = _Backend()..switchedOff = true;
    await tester.pumpWidget(MaterialApp(home: ManualPaymentScreen(sessionId: 41, api: _api(b))));
    await tester.pumpAndSettle();
    expect(find.text("Online payment isn't available right now."), findsOneWidget);
  });

  testWidgets('the receipt shows the invoice and can be shared', (tester) async {
    _bigScreen(tester);
    final b = _Backend();
    await tester.pumpWidget(MaterialApp(home: ReceiptScreen(paymentId: 12, api: PaymentsApi(ApiClient(client: b.client, tokens: _Tokens())))));
    await tester.pumpAndSettle();
    expect(find.text('MC-2026-000012'), findsOneWidget);
    expect(find.text('Dr. Sara Ahmed'), findsOneWidget);
    expect(find.text('50 minutes'), findsOneWidget);
    expect(find.text('Share receipt'), findsOneWidget);
  });
}
