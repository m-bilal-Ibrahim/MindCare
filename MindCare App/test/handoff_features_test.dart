import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:mindcare_mobile/core/services/api_client.dart';
import 'package:mindcare_mobile/core/services/chat_api.dart';
import 'package:mindcare_mobile/models/community_data.dart';
import 'package:mindcare_mobile/models/payment_data.dart';
import 'package:mindcare_mobile/providers/journal_provider.dart';
import 'package:mindcare_mobile/providers/therapy_provider.dart';
import 'package:mindcare_mobile/screens/messaging/enquiry_screen.dart';
import 'package:mindcare_mobile/screens/premium/journal_entry_screen.dart';
import 'package:mindcare_mobile/widgets/circles/post_card.dart';
import 'package:provider/provider.dart';

class _Tokens implements TokenStore {
  @override
  Future<String?> access() async => 'token';
  @override
  Future<String?> refresh() async => null;
  @override
  Future<void> save({required String access, String? refresh}) async {}
  @override
  Future<void> clear() async {}
}

ApiClient _api(http.Response Function(http.Request) answer) => ApiClient(tokens: _Tokens(), client: MockClient((r) async => answer(r)));
http.Response _json(Object body, [int status = 200]) => http.Response(jsonEncode(body), status);

void main() {
  testWidgets('a journal entry is shared only after a yes, and can be taken back', (tester) async {
    final calls = <String>[];
    Map<String, dynamic> entry(bool shared) => {'id': 5, 'created_at': '2026-12-20T10:00:00Z', 'body': 'A calm day.', 'title': '', 'mood': null, 'shared_at': shared ? '2026-12-29T10:00:00Z' : null};
    final journal = JournalProvider(_api((r) {
      if (r.method != 'GET') calls.add('${r.method} ${r.url.path.split('/api/v1').last}');
      return switch (r.method) {
        'POST' => _json(entry(true)),
        'DELETE' => _json(entry(false)),
        _ => _json({'count': 1, 'next': null, 'results': [entry(false)]}),
      };
    }));
    await tester.runAsync(journal.load);
    await tester.pumpWidget(ChangeNotifierProvider.value(value: journal, child: const MaterialApp(home: JournalEntryScreen(entryId: '5'))));
    await tester.pumpAndSettle();

    await tester.tap(find.byType(Switch));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Cancel'));
    await tester.pumpAndSettle();
    expect(calls, isEmpty);

    await tester.tap(find.byType(Switch));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Share'));
    await tester.pumpAndSettle();
    expect(find.text('Shared with your psychologist'), findsOneWidget);

    await tester.tap(find.byType(Switch));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Stop sharing'));
    await tester.pumpAndSettle();
    expect(find.text('Share with my psychologist'), findsOneWidget);
    expect(calls, ['POST /journals/entries/5/share/', 'DELETE /journals/entries/5/share/']);
  });

  testWidgets('the first message opens the enquiry and the box closes when it must', (tester) async {
    final sent = <String>[];
    Map<String, dynamic> detail(bool canSend) => {
          'id': 9,
          'status': 'open',
          'can_send': canSend,
          'other_party': {'psychologist_id': 12, 'name': 'Dr. Sara Ahmed'},
          'messages': [
            {'id': 1, 'body': 'Do you see students?', 'is_mine': true, 'created_at': '2026-12-29T10:00:00Z'},
          ],
          'safety_notice': 'Not for emergencies.',
        };
    final api = _api((r) {
      if (r.method == 'GET') return _json(detail(false));
      sent.add('${r.url.path.split('/api/v1').last} ${r.body}');
      return _json(detail(sent.length == 1), 201);
    });
    await tester.pumpWidget(MaterialApp(home: EnquiryScreen(psychologistId: 12, name: 'Dr. Sara Ahmed', api: api)));
    await tester.pumpAndSettle();
    expect(find.textContaining('not for emergencies'), findsOneWidget); // before typing
    expect(find.text('Request care'), findsNothing);

    await tester.enterText(find.byType(TextField), 'Do you see students?');
    await tester.pump();
    await tester.tap(find.byTooltip('Send'));
    await tester.pumpAndSettle();
    expect(find.text('Do you see students?'), findsOneWidget);
    expect(find.text('Request care'), findsOneWidget);

    await tester.enterText(find.byType(TextField), 'And evenings?');
    await tester.pump();
    await tester.tap(find.byTooltip('Send'));
    await tester.pumpAndSettle();
    expect(find.byType(TextField), findsNothing);
    expect(find.text('You can write again once they reply.'), findsOneWidget);
    expect(sent, [
      '/messaging/enquiries/ {"psychologist":12,"body":"Do you see students?"}',
      '/messaging/enquiries/9/messages/ {"body":"And evenings?"}',
    ]);
    await tester.pumpWidget(const SizedBox()); // stops the poll
  });

  test('a private profile takes no enquiries', () async {
    expect(await TherapyProvider(_api((_) => _json({'detail': 'Not found.'}, 404))).hasPublicProfile(3), isFalse);
    expect(await TherapyProvider(_api((_) => _json({'id': 3}))).hasPublicProfile(3), isTrue);
  });

  test('SOS uses phone and says how close an organisation is', () {
    final r = EmergencyResources.fromJson({
      'ngos': [
        {'organization_name': 'Umeed', 'phone': '+924211', 'official_phone': '+92000', 'match': 'province'},
        {'organization_name': 'Older', 'official_phone': '+92111'},
      ],
    });
    expect(r.ngos.first, (name: 'Umeed', number: '+924211', detail: 'Helps in your province'));
    expect(r.ngos.last.number, '+92111');
  });

  testWidgets('a psychologist is marked in a community', (tester) async {
    final author = Author.fromJson({'name': 'Dr. Sara Ahmed', 'is_anonymous': false, 'is_psychologist': true});
    await tester.pumpWidget(MaterialApp(home: Scaffold(body: AuthorName(author: author))));
    expect(find.text('Psychologist'), findsOneWidget);
  });

  test('the payment kind and the community notice are read', () {
    expect(PayMethod.fromJson({'id': 1, 'kind': 'nayapay', 'kind_label': 'NayaPay'}).kind, 'nayapay');
    expect(Circle.fromJson({'id': 1, 'psychologists_notice': 'Psychologists will be able to read.'}).psychologistsNotice, isNotEmpty);
  });
}
