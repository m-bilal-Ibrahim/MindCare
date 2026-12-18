import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:provider/provider.dart';

import 'package:mindcare_mobile/core/services/api_client.dart';
import 'package:mindcare_mobile/core/services/chat_api.dart';
import 'package:mindcare_mobile/core/utils/validators.dart';
import 'package:mindcare_mobile/providers/aida_chat_provider.dart';
import 'package:mindcare_mobile/providers/user_session_provider.dart';
import 'package:mindcare_mobile/screens/home/aida_chat_screen.dart';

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

const _noticeText = 'Aida is an AI assistant, not a psychologist.';
const _waking = 'Aida is waking up. Please try again in a minute. If you need help now, use SOS or message your psychologist.';

Map<String, dynamic> _conversation({int count = 0}) =>
    {'id': 4, 'status': 'open', 'message_count': count, 'created_at': '2026-12-14T10:00:00Z', 'updated_at': '2026-12-14T10:00:00Z', 'closed_at': null};

/// Fake chat backend with the shapes from ai-chat.md.
class _Backend {
  final requests = <String>[];
  final bodies = <String, Object?>{};
  bool accepted = false;
  String tone = 'gentle';

  /// What the next POST messages/ (or retry/) answers.
  http.Response Function()? nextReply;

  static http.Response reply({String text = 'That sounds hard.', String safety = 'none', List<Object> actions = const [], Object? emergency}) =>
      _json({
        'conversation': _conversation(count: 2),
        'message': {'id': 9, 'role': 'assistant', 'text': text, 'safety': safety, 'answered': true, 'created_at': '2026-12-14T10:00:05Z', 'actions': actions},
        'emergency': emergency,
      }, 201);

  MockClient get client => MockClient((req) async {
        final path = req.url.path.replaceFirst(RegExp(r'^.*/api/v1'), '');
        final key = '${req.method} $path';
        requests.add(key);
        if (req.body.isNotEmpty) bodies[key] = jsonDecode(req.body);
        switch (key) {
          case 'GET /chat/notice/':
            return _json({'version': '2026-12-11', 'text': _noticeText, 'accepted': accepted, 'accepted_at': null});
          case 'POST /chat/notice/':
            accepted = true;
            return _json({'version': '2026-12-11', 'text': _noticeText, 'accepted': true, 'accepted_at': '2026-12-14T10:00:00Z'});
          case 'GET /chat/preferences/':
            return _json({'tone': tone});
          case 'PUT /chat/preferences/':
            tone = (bodies[key] as Map)['tone'] as String;
            return _json({'tone': tone});
          case 'POST /chat/conversations/':
            return _json(_conversation(), 201);
          case 'POST /chat/conversations/4/messages/':
          case 'POST /chat/conversations/4/retry/':
            return (nextReply ?? () => reply())();
          case 'POST /chat/conversations/4/close/':
            return _json({..._conversation(count: 2), 'status': 'closed'});
          case 'POST /chat/conversations/4/sos/':
            return _json({
              'message': 'If you are in immediate danger, call your local emergency number now.',
              'helplines': [],
              'hospitals': [],
              'ngos': [],
              'psychologist': null,
              'alert': {'id': 12, 'status': 'open', 'contacts_notified': 1, 'psychologist_notified': true},
            }, 201);
        }
        return _json({'detail': 'Not found.'}, 404);
      });
}

AidaChatProvider _provider(_Backend b) => AidaChatProvider(ChatApi(ApiClient(client: b.client, tokens: _Tokens())));

Future<void> _open(WidgetTester tester, AidaChatProvider chat) async {
  tester.view.physicalSize = const Size(1200, 3600);
  tester.view.devicePixelRatio = 3;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(MultiProvider(
    providers: [
      ChangeNotifierProvider(create: (_) => UserSessionProvider()..setName('Test Patient')),
      ChangeNotifierProvider.value(value: chat),
    ],
    child: const MaterialApp(home: AidaChatScreen()),
  ));
  await tester.pumpAndSettle();
}

Future<void> _say(WidgetTester tester, String text) async {
  await tester.enterText(find.byType(TextField), text);
  await tester.tap(find.byTooltip('Send'));
  await tester.pumpAndSettle();
}

void main() {
  test('chat message rule mirrors validation-rules.md', () {
    expect(Validators.chatMessage('ok'), isNull);
    expect(Validators.chatMessage('10?'), isNull);
    expect(Validators.chatMessage('   '), 'Message must be between 1 and 1000 characters.');
    expect(Validators.chatMessage('a' * 1001), 'Message must be between 1 and 1000 characters.');
    expect(Validators.chatMessage('<b>hi</b>'), "Message can't contain HTML tags.");
    expect(Validators.chatMessage('?!...'), 'Message must contain at least one letter or number.');
  });

  testWidgets('the notice comes first; accepting it sends its version', (tester) async {
    final b = _Backend();
    await _open(tester, _provider(b));
    expect(find.text(_noticeText), findsOneWidget);
    expect(find.byType(TextField), findsNothing);

    await tester.tap(find.text('I understand'));
    await tester.pumpAndSettle();
    expect(b.bodies['POST /chat/notice/'], {'version': '2026-12-11'});
    expect(find.text("Hi Test, I'm Aida."), findsOneWidget);
    expect(find.text('Aida is an AI, not a psychologist. In an emergency, use SOS.'), findsOneWidget);
  });

  testWidgets('a reply shows its actions, the wellness note and the concern card', (tester) async {
    final b = _Backend()..accepted = true;
    b.nextReply = () => _Backend.reply(safety: 'concern', actions: [
          {'type': 'wellness', 'label': 'Sleep resources', 'category': 'sleep', 'note': 'General resources, not a personal plan.', 'items': [{'id': 3, 'title': 'Wind-down routine', 'kind': 'practice'}]},
          {'type': 'message_psychologist', 'label': 'Message your psychologist', 'relationship_id': 12},
          {'type': 'something_new', 'label': 'Ignored'},
        ]);
    await _open(tester, _provider(b));
    await _say(tester, "I can't sleep.");

    expect(b.requests, containsAllInOrder(['POST /chat/conversations/', 'POST /chat/conversations/4/messages/']));
    expect(b.bodies['POST /chat/conversations/4/messages/'], {'text': "I can't sleep."});
    expect(find.text("I can't sleep."), findsOneWidget);
    expect(find.text('That sounds hard.'), findsOneWidget);
    expect(find.text('Wind-down routine'), findsOneWidget);
    expect(find.text('General resources, not a personal plan.'), findsOneWidget);
    expect(find.text('Message your psychologist'), findsOneWidget);
    expect(find.text('Ignored'), findsNothing);
    expect(find.text('It might help to talk to your psychologist.'), findsOneWidget);
  });

  testWidgets('a crisis shows SOS in the chat and only presses it on a tap', (tester) async {
    final b = _Backend()..accepted = true;
    b.nextReply = () => _Backend.reply(text: 'You matter. Please reach out now.', safety: 'crisis', emergency: {
          'message': 'If you are in immediate danger, call your local emergency number now.',
          'helplines': [{'id': 1, 'name': 'Umang', 'number': '0311 7786264', 'description': '', 'country': 'PK'}],
          'hospitals': [],
          'ngos': [],
          'psychologist': {'id': 7, 'full_name': 'Dr Sana'},
        });
    await _open(tester, _provider(b));
    await _say(tester, 'I want it all to stop.');

    expect(find.text('Press SOS'), findsOneWidget);
    expect(find.text('Umang'), findsOneWidget);
    expect(find.text('Your psychologist: Dr Sana'), findsOneWidget);
    expect(b.requests, isNot(contains('POST /chat/conversations/4/sos/')));

    await tester.tap(find.text('Press SOS'));
    await tester.pumpAndSettle();
    expect(b.requests.where((r) => r == 'POST /chat/conversations/4/sos/'), hasLength(1));
    expect(find.text('SOS sent. We let your emergency contacts and your psychologist know.'), findsOneWidget);
  });

  testWidgets('a 503 offers Try again, which retries without resending', (tester) async {
    final b = _Backend()..accepted = true;
    b.nextReply = () => _json({'detail': _waking, 'message_id': 8}, 503);
    await _open(tester, _provider(b));
    await _say(tester, 'Hello');

    expect(find.text(_waking), findsOneWidget);
    expect(find.text('Hello'), findsOneWidget);

    b.nextReply = null;
    await tester.tap(find.text('Try again'));
    await tester.pumpAndSettle();
    expect(b.requests.where((r) => r.endsWith('/messages/')), hasLength(1));
    expect(b.requests, contains('POST /chat/conversations/4/retry/'));
    expect(find.text('That sounds hard.'), findsOneWidget);
    expect(find.text(_waking), findsNothing);
  });

  testWidgets('429 says to slow down and gives the text back', (tester) async {
    final b = _Backend()..accepted = true;
    b.nextReply = () => _json({'detail': 'Request was throttled.'}, 429);
    await _open(tester, _provider(b));
    await _say(tester, 'Hello again');

    expect(find.text(AidaChatProvider.tooManyMessages), findsOneWidget);
    expect(tester.widget<TextField>(find.byType(TextField)).controller!.text, 'Hello again');
  });

  testWidgets('409 notice_required shows the notice again', (tester) async {
    final b = _Backend()..accepted = true;
    b.nextReply = () {
      b.accepted = false;
      return _json({'detail': 'Please read and accept the chat notice first.', 'code': 'notice_required'}, 409);
    };
    await _open(tester, _provider(b));
    await _say(tester, 'Hello');
    expect(find.text(_noticeText), findsOneWidget);
    expect(find.text('I understand'), findsOneWidget);
  });

  testWidgets('the input checks the message rule before sending', (tester) async {
    final b = _Backend()..accepted = true;
    await _open(tester, _provider(b));
    await _say(tester, '<b>hi</b>');
    expect(find.text("Message can't contain HTML tags."), findsOneWidget);
    expect(b.requests, isNot(contains('POST /chat/conversations/')));
  });

  testWidgets('End chat closes the conversation', (tester) async {
    final b = _Backend()..accepted = true;
    final chat = _provider(b);
    await _open(tester, chat);
    await _say(tester, 'Hello');
    await tester.tap(find.text('End chat'));
    await tester.pumpAndSettle();
    expect(b.requests, contains('POST /chat/conversations/4/close/'));
    expect(chat.messages, isEmpty);
    expect(chat.conversation, isNull);
  });

  test('tone loads and saves through preferences', () async {
    final b = _Backend();
    final chat = _provider(b);
    expect(await chat.loadTone(), isNull);
    expect(chat.tone, 'gentle');
    expect(await chat.saveTone('direct'), isNull);
    expect(b.bodies['PUT /chat/preferences/'], {'tone': 'direct'});
    expect(chat.tone, 'direct');
  });
}
