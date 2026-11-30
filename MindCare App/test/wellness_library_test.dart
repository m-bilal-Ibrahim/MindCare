import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:provider/provider.dart';

import 'package:mindcare_mobile/core/services/api_client.dart';
import 'package:mindcare_mobile/core/services/wellness_api.dart';
import 'package:mindcare_mobile/models/wellness_data.dart';
import 'package:mindcare_mobile/providers/wellness_provider.dart';
import 'package:mindcare_mobile/screens/care/breathing_player_screen.dart';
import 'package:mindcare_mobile/screens/wellness/wellness_detail_screen.dart';
import 'package:mindcare_mobile/screens/wellness/wellness_library_screen.dart';
import 'package:mindcare_mobile/widgets/wellness/wellness_widgets.dart';

class _MemoryTokens implements TokenStore {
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

const _disclaimer = 'General wellbeing information, not medical advice.';

Map<String, dynamic> _card(int id, String title, {String kind = 'practice', String category = 'stress_reduction', bool fav = false}) => {
      'id': id,
      'kind': kind,
      'category': category,
      'title': title,
      'summary': 'Summary of $title',
      'duration_minutes': 3,
      'difficulty': 'gentle',
      'image_url': null,
      'has_audio': false,
      'is_favourite': fav,
    };

/// A fake backend with the shapes from docs/handoff/wellness.md.
class _FakeBackend {
  List<Map<String, dynamic>> published = [_card(7, 'Box breathing'), _card(8, 'Sleep hygiene', kind: 'article', category: 'sleep')];
  final requests = <String>[];
  bool refuseFavourite = false;

  MockClient get client => MockClient((req) async {
        await Future<void>.delayed(const Duration(milliseconds: 50)); // so skeletons show
        final path = req.url.path.replaceFirst(RegExp(r'^.*/api/v1'), '');
        requests.add('${req.method} $path${req.url.hasQuery ? '?${req.url.query}' : ''}');
        if (path == '/wellness/items/') {
          final q = req.url.queryParameters;
          final results = published.where((i) => q['category'] == null || i['category'] == q['category']).toList();
          return _json({'count': results.length, 'next': null, 'previous': null, 'disclaimer': _disclaimer, 'results': results});
        }
        if (path == '/wellness/favourites/') {
          final results = published.where((i) => i['is_favourite'] == true).toList();
          return _json({'count': results.length, 'next': null, 'previous': null, 'results': results});
        }
        final fav = RegExp(r'^/wellness/items/(\d+)/favourite/$').firstMatch(path);
        if (fav != null) {
          if (refuseFavourite) return _json({'non_field_errors': ['You can save up to 200 items.']}, 400);
          if (req.method == 'DELETE') return http.Response('', 204);
          return _json({'is_favourite': true});
        }
        if (path == '/wellness/items/7/') {
          return _json({
            ..._card(7, 'Box breathing'),
            'body': '',
            'steps': ['Breathe in for 4.', 'Hold for 4.', 'Breathe out for 4.'],
            'safety_note': 'Stop if you feel dizzy.',
            'source': null,
            'video_url': 'https://www.youtube.com/watch?v=abc',
            'audio_url': null,
            'audio_type': null,
            'breathing': {'breath_in_seconds': 4, 'breath_hold_seconds': 4, 'breath_out_seconds': 4, 'breath_hold_after_out_seconds': 4},
            'updated_at': '2026-11-20T10:00:00Z',
            'disclaimer': _disclaimer,
          });
        }
        return _json({'detail': 'Not found.'}, 404);
      });
}

WellnessProvider _provider(_FakeBackend b) => WellnessProvider(WellnessApi(ApiClient(client: b.client, tokens: _MemoryTokens())));

Widget _wrap(Widget child, WellnessProvider p) => ChangeNotifierProvider.value(value: p, child: MaterialApp(home: child));

void _bigScreen(WidgetTester tester) {
  tester.view.physicalSize = const Size(1500, 4200);
  tester.view.devicePixelRatio = 3;
  addTearDown(tester.view.reset);
}

void main() {
  test('filters become the backend query', () {
    const f = WellnessFilters(category: WellnessCategory.sleep, kind: WellnessKind.practice, difficulty: Difficulty.gentle, maxDuration: 10, search: '  calm ');
    expect(f.toQuery(), {'category': 'sleep', 'kind': 'practice', 'difficulty': 'gentle', 'max_duration': '10', 'search': 'calm'});
    expect(const WellnessFilters().isEmpty, isTrue);
  });

  test('a detail with a breathing pattern feeds the breathing player', () async {
    final d = await WellnessApi(ApiClient(client: _FakeBackend().client, tokens: _MemoryTokens())).item(7);
    expect(d.safetyNote, 'Stop if you feel dizzy.');
    expect(d.steps, hasLength(3));
    expect(d.audioUrl, isNull);
    expect(d.breathing!.cycleSeconds, 16);
    expect(d.breathing!.totalSeconds, 180);
  });

  test('a refused favourite rolls the heart back', () async {
    final b = _FakeBackend()..refuseFavourite = true;
    final p = _provider(b);
    await p.loadLibrary();
    final item = p.library.data!.first;
    final error = await p.toggleFavourite(item);
    expect(error, 'You can save up to 200 items.');
    expect(p.isFavourite(item), isFalse);
  });

  testWidgets('library shows the empty state until something is published', (tester) async {
    _bigScreen(tester);
    final b = _FakeBackend()..published = [];
    await tester.pumpWidget(_wrap(const WellnessLibraryScreen(), _provider(b)));
    await tester.pump();
    expect(find.byType(WellnessListSkeleton), findsOneWidget);
    await tester.pumpAndSettle();
    expect(find.text('The library is being prepared'), findsOneWidget);
  });

  testWidgets('library lists cards, filters by category and saves with the heart', (tester) async {
    _bigScreen(tester);
    final b = _FakeBackend();
    await tester.pumpWidget(_wrap(const WellnessLibraryScreen(), _provider(b)));
    await tester.pumpAndSettle();

    expect(find.text('Box breathing'), findsOneWidget);
    expect(find.text('Sleep hygiene'), findsOneWidget);
    expect(find.text(_disclaimer), findsOneWidget);

    await tester.ensureVisible(find.widgetWithText(WellnessPill, 'Sleep'));
    await tester.tap(find.widgetWithText(WellnessPill, 'Sleep'));
    await tester.pumpAndSettle();
    expect(b.requests.last, contains('category=sleep'));
    expect(find.text('Box breathing'), findsNothing);

    await tester.tap(find.byIcon(Icons.favorite_border).last);
    await tester.pumpAndSettle();
    expect(b.requests.last, 'PUT /wellness/items/8/favourite/');
    expect(find.byIcon(Icons.favorite), findsOneWidget);
  });

  testWidgets('detail shows safety note before steps, the disclaimer, and opens the breathing player', (tester) async {
    _bigScreen(tester);
    await tester.pumpWidget(_wrap(const WellnessDetailScreen(id: 7), _provider(_FakeBackend())));
    await tester.pump();
    expect(find.byType(WellnessDetailSkeleton), findsOneWidget);
    await tester.pumpAndSettle();

    final safety = tester.getTopLeft(find.text('Stop if you feel dizzy.')).dy;
    final firstStep = tester.getTopLeft(find.text('Breathe in for 4.')).dy;
    expect(safety, lessThan(firstStep));
    expect(find.text(_disclaimer), findsOneWidget);
    expect(find.text('Watch the video'), findsOneWidget);

    await tester.tap(find.text('Start breathing'));
    await tester.pumpAndSettle();
    expect(find.byType(BreathingPlayerScreen), findsOneWidget);
  });

  testWidgets('a hidden item says it is no longer available', (tester) async {
    _bigScreen(tester);
    await tester.pumpWidget(_wrap(const WellnessDetailScreen(id: 99), _provider(_FakeBackend())));
    await tester.pumpAndSettle();
    expect(find.text('This resource is no longer available.'), findsOneWidget);
  });
}
