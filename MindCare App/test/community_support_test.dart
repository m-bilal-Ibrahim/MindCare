import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:provider/provider.dart';

import 'package:mindcare_mobile/core/services/api_client.dart';
import 'package:mindcare_mobile/core/services/community_api.dart';
import 'package:mindcare_mobile/models/community_data.dart';
import 'package:mindcare_mobile/providers/circles_provider.dart';
import 'package:mindcare_mobile/providers/community_provider.dart';
import 'package:mindcare_mobile/providers/notifications_provider.dart';
import 'package:mindcare_mobile/screens/circles/activity_detail_screen.dart';
import 'package:mindcare_mobile/screens/circles/blocked_people_screen.dart';
import 'package:mindcare_mobile/screens/circles/create_circle_screen.dart';
import 'package:mindcare_mobile/screens/circles/create_post_screen.dart';
import 'package:mindcare_mobile/screens/circles/creator_application_screen.dart';
import 'package:mindcare_mobile/screens/circles/post_detail_screen.dart';
import 'package:mindcare_mobile/screens/home/circles_screen.dart';
import 'package:mindcare_mobile/screens/notifications/notifications_screen.dart';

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

Map<String, dynamic> _page(List<Object> results, [Map<String, dynamic> extra = const {}]) =>
    {'count': results.length, 'next': null, 'previous': null, 'results': results, ...extra};

const _circle = {
  'id': 3, 'name': 'Calm Mornings', 'description': 'Small steps and quiet wins.', 'topic': 'anxiety', 'status': 'open',
  'creator_name': 'Daniyal Shah', 'member_count': 14, 'is_member': true, 'is_creator': false, 'created_at': '2026-11-01T09:00:00Z',
};

Map<String, dynamic> _post({List<String> mine = const []}) => {
      'id': 41,
      'community': {'id': 3, 'name': 'Calm Mornings'},
      'body': 'I sat in the park for ten minutes today.',
      'author': {'name': 'Member-4f2a9c', 'is_anonymous': true, 'is_mine': false, 'is_creator': false},
      'comment_count': 2,
      'reactions': {'heart': 3, 'hug': 1},
      'my_reactions': mine,
      'created_at': '2026-12-01T09:00:00Z',
    };

const _activity = {
  'id': 5, 'community': 3, 'activity_type': 'walk', 'title': 'Saturday morning walk', 'description': 'A slow walk, no need to talk.',
  'meeting_place': null, 'city': {'id': 5, 'name': 'Lahore', 'country': 'PK'}, 'starts_at': '2026-12-12T04:00:00Z',
  'spots': 6, 'spots_taken': 2, 'signed_up': false, 'is_organiser': false, 'status': 'scheduled', 'attendees': null,
};

const _safety = 'Meet in public places. MindCare does not check who comes.';

/// A fake backend with the shapes from docs/handoff/community.md.
class _Backend {
  final requests = <String>[];
  final bodies = <String, Object?>{};
  Map<String, dynamic> me = {
    'application': null, 'can_apply': true, 'can_apply_from': null, 'can_create': false, 'open_communities': 0,
    'max_open_communities': 3, 'is_profile_public': false, 'ban': null,
  };
  bool privateProfile = true;

  MockClient get client => MockClient((req) async {
        await Future<void>.delayed(const Duration(milliseconds: 20));
        final path = req.url.path.replaceFirst(RegExp(r'^.*/api/v1'), '');
        final key = '${req.method} $path';
        requests.add('$key${req.url.hasQuery ? '?${req.url.query}' : ''}');
        if (req.body.isNotEmpty) bodies[key] = jsonDecode(req.body);
        switch (key) {
          case 'GET /communities/me/':
            return _json(me);
          case 'GET /communities/':
            return _json(_page([_circle]));
          case 'GET /communities/feed/':
          case 'GET /communities/3/posts/':
            return _json(_page([_post()]));
          case 'GET /communities/posts/41/':
            return _json(_post());
          case 'GET /communities/posts/41/comments/':
            return _json(_page([]));
          case 'PUT /communities/posts/41/reactions/heart/':
            return http.Response('', 204);
          case 'POST /communities/3/posts/':
            final b = jsonDecode(req.body) as Map<String, dynamic>;
            if (b['is_anonymous'] == false && privateProfile) {
              return _json({'is_anonymous': ['Make your profile public to post under your real name.']}, 400);
            }
            return _json(_post(), 201);
          case 'POST /communities/reports/':
            return _json({
              'id': 9, 'reason': 'self_harm', 'created_at': '2026-12-03T10:00:00Z',
              'safety': {'notice': 'Thank you for telling us.', 'helplines': [{'id': 1, 'name': 'Umang', 'number': '0311 7786264', 'description': ''}]},
            }, 201);
          case 'GET /communities/activities/5/':
            return _json(_activity);
          case 'GET /communities/3/activities/':
            return _json(_page([_activity], {'safety_notice': _safety}));
          case 'POST /communities/activities/5/signup/':
            return _json({..._activity, 'signed_up': true, 'meeting_place': 'Gate 2 of the park', 'spots_taken': 3});
          case 'GET /communities/blocks/':
            return _json(_page([{'id': 2, 'name': 'Member-77aa01', 'is_anonymous': true, 'community': {'id': 3, 'name': 'Calm Mornings'}, 'created_at': '2026-12-01T09:00:00Z'}]));
          case 'DELETE /communities/blocks/2/':
            return http.Response('', 204);
          case 'GET /notifications/':
            return _json(_page([
              {'id': 7, 'type': 'community_comment', 'title': 'New comment', 'body': 'Someone commented on your post.', 'target_type': 'community_post',
               'target_id': 41, 'is_read': false, 'read_at': null, 'created_at': '2026-12-03T08:00:00Z'},
            ]));
          case 'POST /notifications/7/read/':
            return _json({'id': 7, 'is_read': true});
        }
        return _json({'detail': 'Not found.'}, 404);
      });
}

Widget _wrap(Widget child, _Backend b) {
  final client = ApiClient(client: b.client, tokens: _Tokens());
  return MultiProvider(
    providers: [
      ChangeNotifierProvider(create: (_) => CirclesProvider(CommunityApi(client))),
      ChangeNotifierProvider(create: (_) => CommunityProvider()),
      ChangeNotifierProvider(create: (_) => NotificationsProvider(client)),
    ],
    child: MaterialApp(home: child),
  );
}

void _bigScreen(WidgetTester tester) {
  tester.view.physicalSize = const Size(1500, 4200);
  tester.view.devicePixelRatio = 3;
  addTearDown(tester.view.reset);
}

void main() {
  test('a post keeps the nickname exactly and knows my reactions', () {
    final p = Post.fromJson(_post(mine: ['hug']));
    expect(p.author.name, 'Member-4f2a9c');
    expect(p.myReactions, {Reaction.hug});
    final hearted = p.withReaction(Reaction.heart, true);
    expect(hearted.hearts, 4);
    expect(hearted.myReactions, {Reaction.hug, Reaction.heart});
    expect(Activity.fromJson(_activity).meetingPlace, isNull);
  });

  test('form rules mirror validation-rules.md', () {
    expect(messageError('   ', label: 'Post', max: 2000), 'Post must be between 1 and 2000 characters.');
    expect(messageError('<b>hi</b>', label: 'Post', max: 2000), "Post can't contain HTML tags.");
    expect(messageError('?!', label: 'Comment', max: 1000), 'Comment must contain at least one letter or number.');
    expect(messageError('ok', label: 'Comment', max: 1000), isNull);
    expect(circleNameError('Hi'), 'Community name must be between 3 and 60 characters.');
    expect(circleNameError('Calm <Mornings>'), contains('can only contain letters'));
    expect(circleNameError('Calm Mornings'), isNull);
  });

  testWidgets('Circles tab shows the ban, my circles and the feed, and hearts a post', (tester) async {
    _bigScreen(tester);
    final b = _Backend()..me['ban'] = {'ends_at': '2026-12-08T00:00:00Z', 'reason': 'harassment', 'message': 'Your community posting is paused until 2026-12-08.'};
    await tester.pumpWidget(_wrap(const CirclesScreen(), b));
    await tester.pump();
    await tester.pumpAndSettle();

    expect(find.text('Your community posting is paused until 2026-12-08.'), findsOneWidget);
    expect(find.text('Calm Mornings'), findsWidgets);
    expect(find.text('Member-4f2a9c'), findsOneWidget);

    await tester.tap(find.bySemanticsLabel('Heart, 3'));
    await tester.pumpAndSettle();
    expect(b.requests, contains('PUT /communities/posts/41/reactions/heart/'));
    expect(find.bySemanticsLabel('Heart, 4'), findsOneWidget);
  });

  testWidgets('new post is anonymous by default and shows the backend message when named posting is refused', (tester) async {
    _bigScreen(tester);
    final b = _Backend();
    await tester.pumpWidget(_wrap(CreatePostScreen(initialCircle: Circle.fromJson(_circle)), b));
    await tester.pumpAndSettle();

    expect(find.textContaining('reviewed for safety'), findsNothing);
    expect(find.textContaining('always anonymous'), findsNothing);
    expect(tester.widget<SwitchListTile>(find.byType(SwitchListTile)).value, isTrue);

    await tester.enterText(find.byType(TextField), 'Feeling a bit better today.');
    await tester.pump();
    expect(find.text('27 / 2000'), findsOneWidget);

    await tester.tap(find.byType(SwitchListTile));
    await tester.pump();
    await tester.tap(find.text('Post'));
    await tester.pumpAndSettle();
    expect(b.bodies['POST /communities/3/posts/'], {'body': 'Feeling a bit better today.', 'is_anonymous': false});
    expect(find.text('Make your profile public to post under your real name.'), findsOneWidget);
  });

  testWidgets('a self-harm report shows the notice and helplines with a call button', (tester) async {
    _bigScreen(tester);
    await tester.pumpWidget(_wrap(const PostDetailScreen(postId: 41), _Backend()));
    await tester.pumpAndSettle();

    await tester.tap(find.byTooltip('Post options'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Report post'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Someone may hurt themselves'));
    await tester.pump();
    await tester.tap(find.text('Send report'));
    await tester.pumpAndSettle();

    expect(find.text('Thank you for telling us.'), findsOneWidget);
    expect(find.text('Umang'), findsOneWidget);
    expect(find.text('Call'), findsOneWidget);
  });

  testWidgets('activity shows the safety notice and the meeting place after signing up', (tester) async {
    _bigScreen(tester);
    final b = _Backend();
    await tester.pumpWidget(_wrap(const ActivityDetailScreen(id: 5), b));
    await tester.pumpAndSettle();

    expect(find.text(_safety), findsOneWidget);
    expect(find.text('The meeting place is shared once you sign up.'), findsOneWidget);

    await tester.tap(find.text('Sign up'));
    await tester.pumpAndSettle();
    expect(b.requests, contains('POST /communities/activities/5/signup/'));
  });

  testWidgets('creator application shows the admin reason when not approved', (tester) async {
    _bigScreen(tester);
    final b = _Backend()
      ..me['can_apply'] = false
      ..me['can_apply_from'] = '2026-12-20T00:00:00Z'
      ..me['application'] = {'id': 1, 'status': 'rejected', 'review_reason': 'Please share a bit more about your experience.', 'created_at': null, 'reviewed_at': null};
    await tester.pumpWidget(_wrap(const CreatorApplicationScreen(), b));
    await tester.pumpAndSettle();

    expect(find.text('Not approved this time'), findsOneWidget);
    expect(find.text('“Please share a bit more about your experience.”'), findsOneWidget);
    expect(find.textContaining('You can apply again from'), findsOneWidget);
  });

  testWidgets('blocked people can be unblocked', (tester) async {
    _bigScreen(tester);
    final b = _Backend();
    await tester.pumpWidget(_wrap(const BlockedPeopleScreen(), b));
    await tester.pumpAndSettle();
    expect(find.text('Member-77aa01'), findsOneWidget);

    await tester.tap(find.text('Unblock'));
    await tester.pumpAndSettle();
    expect(b.requests, contains('DELETE /communities/blocks/2/'));
    expect(find.text('Nobody blocked'), findsOneWidget);
  });

  testWidgets('a community notification opens the post', (tester) async {
    _bigScreen(tester);
    final b = _Backend();
    await tester.pumpWidget(_wrap(const NotificationsScreen(), b));
    await tester.pumpAndSettle();

    await tester.tap(find.text('New comment'));
    await tester.pumpAndSettle();
    expect(b.requests, contains('POST /notifications/7/read/'));
    expect(find.byType(PostDetailScreen), findsOneWidget);
    expect(find.text('I sat in the park for ten minutes today.'), findsOneWidget);
  });

  testWidgets('create circle checks the name before sending', (tester) async {
    _bigScreen(tester);
    final b = _Backend();
    await tester.pumpWidget(_wrap(const CreateCircleScreen(), b));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField).first, 'Hi');
    await tester.pump();
    expect(find.text('Community name must be between 3 and 60 characters.'), findsOneWidget);
  });
}
