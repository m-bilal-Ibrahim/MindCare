import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:mindcare_mobile/core/services/api_client.dart';
import 'package:mindcare_mobile/core/services/community_api.dart';
import 'package:mindcare_mobile/models/community_data.dart';
import 'package:mindcare_mobile/providers/circles_provider.dart';
import 'package:mindcare_mobile/screens/circles/creator_application_screen.dart';
import 'package:mindcare_mobile/screens/home/circles_screen.dart';
import 'package:mindcare_mobile/widgets/circles/creator_card.dart';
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

/// GET communities/me/ as the server answers it.
Map<String, dynamic> _me({String? status, bool public = true, int open = 0, bool wait = false}) => {
      'application': status == null ? null : {'id': 1, 'status': status, 'review_reason': '', 'created_at': '2026-12-20T10:00:00Z'},
      'can_apply': public && !wait && status != 'pending' && status != 'approved',
      'can_apply_from': wait ? '2027-01-20T10:00:00Z' : null,
      'can_create': public && status == 'approved' && open < 3,
      'open_communities': open,
      'max_open_communities': 3,
      'is_profile_public': public,
      'ban': null,
    };

Widget _page(Widget page, Map<String, dynamic> me) {
  final api = ApiClient(
    tokens: _Tokens(),
    client: MockClient((r) async => http.Response(jsonEncode(r.url.path.endsWith('/communities/me/') ? me : {'count': 0, 'next': null, 'results': []}), 200)),
  );
  return ChangeNotifierProvider(create: (_) => CirclesProvider(CommunityApi(api)), child: MaterialApp(home: page));
}

void main() {
  testWidgets('the card follows the application', (tester) async {
    CreatorStep? opened;
    for (final (me, title, step) in [
      (_me(), 'Become a creator', CreatorStep.apply),
      (_me(public: false), 'Become a creator', CreatorStep.apply),
      (_me(status: 'pending'), 'Waiting for review', CreatorStep.apply),
      (_me(status: 'approved', open: 1), 'Start a circle', CreatorStep.startCircle),
      (_me(status: 'approved', public: false), 'Make your profile public', CreatorStep.makePublic),
      (_me(status: 'approved', open: 3), "You're a creator", null),
      (_me(status: 'rejected', wait: true), 'Not approved this time', CreatorStep.apply),
      (_me(status: 'rejected'), 'Apply again', CreatorStep.apply),
    ]) {
      opened = null;
      await tester.pumpWidget(MaterialApp(home: Scaffold(body: CreatorCard(me: CommunityMe.fromJson(me), onOpen: (s) => opened = s))));
      await tester.tap(find.text(title));
      await tester.pumpAndSettle();
      expect(opened, step, reason: title);
    }
  });

  testWidgets('Circles shows the card for a new patient', (tester) async {
    tester.view.physicalSize = const Size(400, 2000);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(_page(const CirclesScreen(), _me()));
    await tester.pumpAndSettle();
    expect(find.text('Become a creator'), findsOneWidget);
  });

  testWidgets('a private profile is told what to do instead of seeing nothing', (tester) async {
    tester.view.physicalSize = const Size(400, 2000);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(_page(const CreatorApplicationScreen(), _me(public: false)));
    await tester.pumpAndSettle();
    expect(find.textContaining('Make your profile public first.'), findsOneWidget);
    expect(find.text('Send application'), findsNothing);
  });

  testWidgets('a public profile gets the form', (tester) async {
    tester.view.physicalSize = const Size(400, 2000);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(_page(const CreatorApplicationScreen(), _me()));
    await tester.pumpAndSettle();
    expect(find.text('Send application'), findsOneWidget);
    expect(find.textContaining('Make your profile public first.'), findsNothing);
  });
}
