import 'package:mindcare_mobile/widgets/home/home_tab_skeleton.dart';
import 'package:mindcare_mobile/widgets/circles/circle_tag_card.dart';
import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:provider/provider.dart';

import 'package:mindcare_mobile/core/security/secure_storage_service.dart';
import 'package:mindcare_mobile/core/services/api_client.dart';
import 'package:mindcare_mobile/providers/therapy_provider.dart';
import 'package:mindcare_mobile/screens/care/saved_psychologists_screen.dart';
import 'package:mindcare_mobile/widgets/care/care_plan_widgets.dart';
import 'package:mindcare_mobile/widgets/common/async_view.dart';
import 'package:mindcare_mobile/widgets/common/page_skeletons.dart';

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

String _jwt(int user) {
  String part(Object m) => base64Url.encode(utf8.encode(jsonEncode(m))).replaceAll('=', '');
  return '${part({'alg': 'x'})}.${part({'user_id': user})}.s';
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  final stored = <String, String>{};

  setUp(() {
    stored.clear();
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(
      const MethodChannel('plugins.it_nomads.com/flutter_secure_storage'),
      (call) async {
        final args = (call.arguments as Map).cast<String, dynamic>();
        switch (call.method) {
          case 'write':
            stored[args['key'] as String] = args['value'] as String;
          case 'read':
            return stored[args['key']];
          case 'delete':
            stored.remove(args['key']);
          case 'deleteAll':
            stored.clear();
        }
        return null;
      },
    );
  });

  TherapyProvider provider() => TherapyProvider(ApiClient(
        tokens: _Tokens(),
        client: MockClient((req) async {
          final path = req.url.path;
          Object body = {'relationship': null, 'results': []};
          if (path.endsWith('/directory/7/')) body = {'id': 7, 'full_name': 'Dr. Sara Ahmed', 'session_fee_pkr': 3000, 'is_accepting_patients': true};
          if (path.endsWith('/directory/8/')) return http.Response('{"detail": "Not found."}', 404);
          return http.Response(jsonEncode(body), 200);
        }),
      ));

  test('saved psychologists survive a restart and signing out, and stay with their account', () async {
    final storage = SecureStorageService.instance;
    await storage.saveAuthToken(_jwt(1));
    expect(await provider().toggleBookmark(7), isTrue);

    final restarted = provider();
    await restarted.loadBookmarks();
    expect(restarted.isBookmarked(7), isTrue);

    await storage.clearAll();
    expect(await storage.getAuthToken(), isNull);
    expect(await provider().toggleBookmark(9), isFalse, reason: 'nobody is signed in');

    await storage.saveAuthToken(_jwt(2));
    final other = provider();
    await other.loadBookmarks();
    expect(other.bookmarkedTherapistIds, isEmpty);

    await storage.saveAuthToken(_jwt(1));
    await restarted.loadBookmarks();
    expect(restarted.bookmarkedTherapistIds, {7});
  });

  testWidgets('the saved page lists them, says who is gone, and removes on tap', (tester) async {
    stored['auth_token'] = _jwt(1);
    stored['saved_psychologists_1'] = '7,8';
    tester.view.physicalSize = const Size(320, 700);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(ChangeNotifierProvider(create: (_) => provider(), child: const MaterialApp(home: SavedPsychologistsScreen())));
    await tester.pumpAndSettle();
    expect(find.text('Dr. Sara Ahmed'), findsOneWidget);
    expect(find.text('1 saved psychologist is not listed on MindCare right now.'), findsOneWidget);

    await tester.tap(find.byTooltip('Remove from saved'));
    await tester.pumpAndSettle();
    expect(find.text('Dr. Sara Ahmed'), findsNothing);
    expect(stored['saved_psychologists_1'], '8');
  });

  testWidgets('a loading page has a background, a title and a way back', (tester) async {
    await tester.pumpWidget(MaterialApp(
      home: AsyncView<int>(page: true, title: 'SCHEDULE', skeleton: const ScheduleSkeleton(), load: () => Completer<int>().future, builder: (_, __, ___) => const Text('done')),
    ));
    await tester.pump();
    expect(find.byType(Scaffold), findsOneWidget);
    expect(find.text('SCHEDULE'), findsOneWidget);
    expect(find.byTooltip('Back'), findsOneWidget);
    await tester.pump(const Duration(seconds: 7));
    expect(find.textContaining('Waking up the MindCare server'), findsOneWidget);
    await tester.pumpWidget(const SizedBox());
  });

  testWidgets('every skeleton fits a small phone', (tester) async {
    tester.view.physicalSize = const Size(320, 640);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    for (final s in const [
      ListSkeleton(heading: true),
      TherapistListSkeleton(withSearch: true),
      TherapistDetailSkeleton(),
      ScheduleSkeleton(),
      ScheduleSkeleton(reschedule: true),
      NotificationsSkeleton(),
      PastSessionsSkeleton(),
      JournalEntriesSkeleton(),
      ContactsSkeleton(),
      SessionSkeleton(),
      ProgressSkeleton(),
      MyCirclesSkeleton(),
      CircleDetailSkeleton(),
      ActivityDetailSkeleton(),
      ConversationSkeleton(inList: true),
      HomeTabSkeleton(tab: 0),
      HomeTabSkeleton(tab: 1),
      HomeTabSkeleton(tab: 2),
      HomeTabSkeleton(tab: 4),
      RewardsSkeleton(),
      SwitchListSkeleton(),
      CarePlanSkeleton(),
    ]) {
      await tester.pumpWidget(MaterialApp(home: AsyncPage(title: 'X', children: [s])));
      await tester.pump(const Duration(milliseconds: 100));
      expect(tester.takeException(), isNull, reason: '$s');
    }
    await tester.pumpWidget(const MaterialApp(home: Scaffold(body: ConversationSkeleton())));
    await tester.pump(const Duration(milliseconds: 100));
    expect(tester.takeException(), isNull);
    await tester.pumpWidget(const SizedBox());
  });
}
