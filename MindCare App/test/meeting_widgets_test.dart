import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:mindcare_mobile/widgets/care/meeting_widgets.dart';

Map<String, dynamic> session({Duration startsIn = const Duration(minutes: 5), String? link = 'https://meet.jit.si/MindCare-x'}) {
  final start = DateTime.now().add(startsIn).toUtc();
  return {
    'id': 1,
    'status': 'confirmed',
    'starts_at': start.toIso8601String(),
    'duration_minutes': 50,
    'joinable_from': start.subtract(const Duration(minutes: 10)).toIso8601String(),
    'video_link': link,
    'meeting_provider': 'jitsi',
    'psychologist': {'full_name': 'Dr Test'},
  };
}

bool enabled(WidgetTester tester) => tester.widget<ButtonStyleButton>(find.byWidgetPredicate((w) => w is ButtonStyleButton)).onPressed != null;

void main() {
  Future<void> pump(WidgetTester tester, Widget child) => tester.pumpWidget(MaterialApp(home: Scaffold(body: Center(child: child))));

  test('joinable only with a link, from ten minutes before until the end', () {
    final now = DateTime.now();
    expect(canJoinNow(session(), now), isTrue);
    expect(canJoinNow(session(startsIn: const Duration(hours: 1)), now), isFalse);
    expect(canJoinNow(session(startsIn: const Duration(hours: -2)), now), isFalse);
    expect(canJoinNow(session(link: null), now), isFalse);
  });

  testWidgets('Join is off before joinable_from and on after it', (tester) async {
    await pump(tester, JoinButton(session: session(startsIn: const Duration(hours: 1))));
    expect(enabled(tester), isFalse);
    expect(find.textContaining('Join from'), findsOneWidget);

    await pump(tester, JoinButton(session: session()));
    expect(enabled(tester), isTrue);
  });

  testWidgets('shows the provider and link', (tester) async {
    await pump(tester, MeetingInfo(session: session()));
    expect(find.text('Jitsi'), findsOneWidget);
    expect(find.text('https://meet.jit.si/MindCare-x'), findsOneWidget);
  });
}
