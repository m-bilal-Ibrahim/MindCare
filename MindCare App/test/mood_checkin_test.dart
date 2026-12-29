import 'dart:async';
import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:mindcare_mobile/core/services/api_client.dart';
import 'package:mindcare_mobile/providers/checkin_provider.dart';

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

/// The check-in rules of the backend: one per day, only today's is editable.
class _Server {
  int? id;
  int? mood;
  int yesterday = -1;
  bool down = false;
  Completer<void>? holdToday;
  Completer<void>? holdInsights;
  final writes = <String>[];

  http.Response _json(Object body, [int status = 200]) => http.Response(jsonEncode(body), status);

  late final provider = CheckinProvider(ApiClient(tokens: _Tokens(), client: MockClient((req) async {
    final path = req.url.path.split('/api/v1').last;
    if (req.method != 'GET') {
      if (down) return _json({}, 500);
      writes.add('${req.method} ${jsonDecode(req.body)['mood']}');
      if (req.method == 'POST') {
        if (id != null) return _json({'non_field_errors': ["You've already checked in today."]}, 400);
        id = 7;
      } else if (path.contains('/$yesterday/')) {
        return _json({'non_field_errors': ['A check-in can only be edited on the day it was made.']}, 400);
      }
      mood = jsonDecode(req.body)['mood'] as int;
      return _json({'id': id, 'mood': mood});
    }
    if (path.endsWith('/today/')) {
      final answer = _json({'check_in': id == null ? null : {'id': id, 'mood': mood}});
      await holdToday?.future;
      return answer;
    }
    if (path.endsWith('/insights/')) {
      await holdInsights?.future;
      return _json({'streak': 1, 'windows': {'30': {'average_mood': 3, 'top_tags': []}}});
    }
    return _json({'results': [], 'next': null});
  })));
}

void main() {
  test('one tap saves, and a second tap saves while the charts still load', () async {
    final s = _Server()..holdInsights = Completer();
    expect(await s.provider.selectDailyMood('great'), isNull);
    expect(s.mood, 5);
    await pumpEventQueue();
    expect(await s.provider.selectDailyMood('low'), isNull);
    expect(s.mood, 2);
    s.holdInsights!.complete();
    await pumpEventQueue();
    expect(s.provider.selectedDailyMoodId, 'low');
  });

  test('a slow first load cannot undo a tap', () async {
    final s = _Server()..holdToday = Completer();
    final loading = s.provider.load();
    await pumpEventQueue();
    expect(await s.provider.selectDailyMood('okay'), isNull);
    s.holdToday!.complete();
    await loading;
    await pumpEventQueue();
    expect(s.provider.selectedDailyMoodId, 'okay');
    expect(s.mood, 3);
  });

  test('tapping before today\'s check-in has loaded edits it', () async {
    final s = _Server()
      ..id = 7
      ..mood = 5;
    expect(await s.provider.selectDailyMood('very_low'), isNull);
    expect(s.mood, 1);
  });

  test('after midnight a tap starts a new check-in', () async {
    final s = _Server()
      ..id = 6
      ..mood = 5;
    await s.provider.load();
    s
      ..id = null
      ..yesterday = 6;
    expect(await s.provider.selectDailyMood('good'), isNull);
    expect(s.id, 7);
    expect(s.mood, 4);
  });

  test('quick taps: the last one is what is saved', () async {
    final s = _Server();
    await Future.wait([for (final m in ['great', 'good', 'low']) s.provider.selectDailyMood(m)]);
    await pumpEventQueue();
    expect(s.mood, 2);
    expect(s.provider.selectedDailyMoodId, 'low');
  });

  test('a failed save goes back to the saved mood and can be tried again', () async {
    final s = _Server();
    await s.provider.selectDailyMood('great');
    await pumpEventQueue();
    s.down = true;
    expect(await s.provider.selectDailyMood('low'), isNotNull);
    expect(s.provider.selectedDailyMoodId, 'great');
    s.down = false;
    expect(await s.provider.selectDailyMood('low'), isNull);
    expect(s.mood, 2);
  });
}
