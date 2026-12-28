import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:provider/provider.dart';

import 'package:mindcare_mobile/core/services/api_client.dart';
import 'package:mindcare_mobile/providers/therapy_provider.dart';
import 'package:mindcare_mobile/screens/messaging/conversation_screen.dart';
import 'package:mindcare_mobile/screens/messaging/messages_screen.dart';
import 'package:mindcare_mobile/widgets/messaging/chat_avatar.dart';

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

Map<String, dynamic> _chat(int id, String name, {bool current = false, int unread = 0, String? last}) => {
      'id': id,
      'other_party': {'id': id + 100, 'role': 'psychologist', 'name': name},
      'last_message_at': last,
      'unread_count': unread,
      'can_send': current,
      'safety_notice': 'Messages are not for emergencies.',
    };

/// The shapes from docs/handoff/messaging.md.
class _Backend {
  final sent = <String>[];
  final chats = [
    _chat(1, 'Dr. New Person', current: true),
    _chat(2, 'Dr. First One', last: '2026-10-01T10:00:00Z'),
    _chat(3, 'Dr. Second One', last: '2026-11-19T09:12:03Z', unread: 2),
  ];

  late final api = ApiClient(
    tokens: _Tokens(),
    client: MockClient((req) async {
      final path = req.url.path.split('/api/v1').last;
      if (req.method == 'POST') {
        if (path.endsWith('/messages/')) sent.add((jsonDecode(req.body) as Map)['body'] as String);
        return http.Response('{"count": 1}', 200);
      }
      if (path == '/messaging/conversations/') return http.Response(jsonEncode({'results': chats}), 200);
      if (path.endsWith('/messages/')) {
        return http.Response(
          jsonEncode({
            'results': [
              {'id': 9, 'body': 'Thank you', 'is_mine': true, 'is_deleted': false, 'can_delete': false, 'created_at': '2026-11-19T09:12:03Z', 'read_at': '2026-11-19T09:20:00Z'},
              {'id': 8, 'body': 'See you Friday', 'is_mine': false, 'is_deleted': false, 'can_delete': false, 'created_at': '2026-11-18T09:12:03Z', 'read_at': '2026-11-18T10:00:00Z'},
            ],
            'next_before': null,
          }),
          200,
        );
      }
      if (path.startsWith('/messaging/conversations/')) {
        final id = int.parse(path.split('/')[3]);
        return http.Response(jsonEncode(chats.firstWhere((c) => c['id'] == id)), 200);
      }
      return http.Response('{"detail": "Not found."}', 404); // photos: nobody is listed
    }),
  );
}

Widget _app(_Backend b, Widget home) =>
    ChangeNotifierProvider(create: (_) => TherapyProvider(b.api), child: MaterialApp(home: home));

void main() {
  testWidgets('chats with past psychologists stay listed, last message first', (tester) async {
    tester.view.physicalSize = const Size(320, 700);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(_app(_Backend(), const MessagesScreen()));
    await tester.pumpAndSettle();

    double y(String name) => tester.getTopLeft(find.text(name)).dy;
    expect(y('Dr. Second One') < y('Dr. First One'), isTrue);
    expect(y('Dr. First One') < y('Dr. New Person'), isTrue);
    expect(find.text('2 new messages'), findsOneWidget);
    expect(find.text('Past psychologist · read only'), findsOneWidget);
    expect(find.text('Your psychologist'), findsOneWidget);
  });

  testWidgets('a past chat can be read but not written in', (tester) async {
    final b = _Backend();
    await tester.pumpWidget(_app(b, ConversationScreen(id: 2, api: b.api)));
    await tester.pumpAndSettle();
    expect(find.text('Dr. First One'), findsOneWidget);
    expect(find.text('See you Friday'), findsOneWidget);
    expect(find.byIcon(Icons.done_all), findsOneWidget);
    expect(find.byType(TextField), findsNothing);
    expect(find.textContaining('care with this psychologist has ended'), findsOneWidget);
    await tester.pumpWidget(const SizedBox());
  });

  testWidgets('the current chat sends, and only when there is text', (tester) async {
    final b = _Backend();
    await tester.pumpWidget(_app(b, ConversationScreen(id: 1, api: b.api)));
    await tester.pumpAndSettle();
    expect(find.text('Messages are not for emergencies.'), findsOneWidget);
    await tester.tap(find.byTooltip('Send'));
    await tester.pumpAndSettle();
    expect(b.sent, isEmpty);

    await tester.enterText(find.byType(TextField), 'Hello doctor');
    await tester.pump();
    await tester.tap(find.byTooltip('Send'));
    await tester.pumpAndSettle();
    expect(b.sent, ['Hello doctor']);
    expect(find.text('Hello doctor'), findsNothing); // the box is empty again
    await tester.pumpWidget(const SizedBox());
  });

  testWidgets('Enter and the Send key send once, Shift+Enter starts a new line', (tester) async {
    final b = _Backend();
    await tester.pumpWidget(_app(b, ConversationScreen(id: 1, api: b.api)));
    await tester.pumpAndSettle();
    final box = find.byType(TextField);

    await tester.enterText(box, 'chakar aa rhy');
    await tester.sendKeyDownEvent(LogicalKeyboardKey.shiftLeft);
    await tester.sendKeyEvent(LogicalKeyboardKey.enter);
    await tester.sendKeyUpEvent(LogicalKeyboardKey.shiftLeft);
    await tester.pumpAndSettle();
    expect(b.sent, isEmpty);
    expect(tester.widget<TextField>(box).controller!.text, 'chakar aa rhy\n');

    await tester.sendKeyEvent(LogicalKeyboardKey.enter);
    await tester.testTextInput.receiveAction(TextInputAction.send); // the browser reports both
    await tester.pumpAndSettle();
    expect(b.sent, ['chakar aa rhy']);
    expect(tester.widget<TextField>(box).controller!.text, isEmpty);

    await tester.enterText(box, 'from the phone');
    await tester.testTextInput.receiveAction(TextInputAction.send);
    await tester.pumpAndSettle();
    expect(b.sent.last, 'from the phone');
    await tester.pumpWidget(const SizedBox());
  });

  testWidgets('the messages icon shows the unread count and opens the list', (tester) async {
    final b = _Backend();
    final therapy = TherapyProvider(b.api);
    await tester.pumpWidget(ChangeNotifierProvider.value(value: therapy, child: const MaterialApp(home: Scaffold(body: MessagesButton()))));
    await therapy.refreshConversations();
    await tester.pumpAndSettle();
    expect(find.text('2'), findsOneWidget);
    await tester.tap(find.byTooltip('Messages, 2 unread'));
    await tester.pumpAndSettle();
    expect(find.byType(MessagesScreen), findsOneWidget);
  });
}
