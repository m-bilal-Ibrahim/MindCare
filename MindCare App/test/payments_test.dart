import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

import 'package:mindcare_mobile/core/services/api_client.dart';
import 'package:mindcare_mobile/core/services/payments_api.dart';
import 'package:mindcare_mobile/models/payment_data.dart';
import 'package:mindcare_mobile/screens/payments/payments_screen.dart';
import 'package:mindcare_mobile/screens/payments/receipt_screen.dart';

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
  bool paid = false;
  bool switchedOff = false;

  MockClient get client => MockClient((req) async {
        await Future<void>.delayed(const Duration(milliseconds: 20));
        final path = req.url.path.replaceFirst(RegExp(r'^.*/api/v1'), '');
        final key = '${req.method} $path';
        requests.add(key);
        switch (key) {
          case 'GET /payments/summary/':
            return _json({
              'sessions_completed': 1,
              'total_paid_pkr': paid ? 6000 : 3000,
              'total_refunded_pkr': 0,
              'unpaid_sessions': paid ? [] : [{'id': 41, 'starts_at': '2026-12-08T10:00:00Z', 'fee_pkr': 3000}],
            });
          case 'GET /payments/':
            return _json({'count': 1, 'next': null, 'previous': null, 'results': [_payment]});
          case 'GET /payments/12/':
            return _json(_payment);
          case 'POST /payments/sessions/41/checkout/':
            if (switchedOff) return _json({'payment': ["Online payment isn't available right now."]}, 400);
            return _json({'payment_id': 13, 'checkout_url': 'https://checkout.stripe.com/c/pay/test_123', 'amount_pkr': 3000});
          case 'POST /payments/sessions/41/refresh/':
            return _json({'session_id': 41, 'payment_status': paid ? 'paid' : 'unpaid'});
        }
        return _json({'detail': 'Not found.'}, 404);
      });
}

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

  testWidgets('pay opens Stripe and only counts as paid once the backend says so', (tester) async {
    _bigScreen(tester);
    final b = _Backend();
    Uri? opened;
    await tester.pumpWidget(MaterialApp(
      home: PaymentsScreen(
        api: PaymentsApi(ApiClient(client: b.client, tokens: _Tokens())),
        openUrl: (u) async {
          opened = u;
          return true;
        },
      ),
    ));
    await tester.pump();
    await tester.pumpAndSettle();

    expect(find.text('PKR 3,000'), findsWidgets);
    expect(find.text('Session with Dr. Sara Ahmed'), findsOneWidget);

    await tester.tap(find.text('Pay PKR 3,000'));
    await tester.pumpAndSettle();
    expect(opened.toString(), 'https://checkout.stripe.com/c/pay/test_123');
    expect(find.text('Pay PKR 3,000'), findsOneWidget); // still unpaid

    await tester.tap(find.text('Check payment'));
    await tester.pumpAndSettle();
    expect(find.textContaining("haven't received this payment yet"), findsOneWidget);
    expect(find.text('Pay PKR 3,000'), findsOneWidget);

    b.paid = true;
    await tester.tap(find.text('Check payment'));
    await tester.pumpAndSettle();
    expect(find.text('Payment received. Thank you.'), findsOneWidget);
    expect(find.text('Nothing to pay right now.'), findsOneWidget);
  });

  testWidgets('when online payment is switched off the backend message shows', (tester) async {
    _bigScreen(tester);
    final b = _Backend()..switchedOff = true;
    await tester.pumpWidget(MaterialApp(
      home: PaymentsScreen(api: PaymentsApi(ApiClient(client: b.client, tokens: _Tokens())), openUrl: (_) async => true),
    ));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Pay PKR 3,000'));
    await tester.pumpAndSettle();
    expect(find.text("Online payment isn't available right now."), findsOneWidget);
    expect(find.text('Check payment'), findsNothing);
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
