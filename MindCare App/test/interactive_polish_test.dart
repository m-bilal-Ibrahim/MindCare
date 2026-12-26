import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:mindcare_mobile/core/utils/country_rules.dart';
import 'package:mindcare_mobile/models/breathing_data.dart';
import 'package:mindcare_mobile/models/profile_data.dart';
import 'package:mindcare_mobile/screens/auth/sign_in_screen.dart';
import 'package:mindcare_mobile/screens/care/breathing_player_screen.dart';
import 'package:mindcare_mobile/widgets/common/sos_button.dart';
import 'package:mindcare_mobile/widgets/profile/character_avatar.dart';
import 'package:mindcare_mobile/widgets/profile/profile_header.dart';

void main() {
  group('CountryRules', () {
    String? check(String number, String? country) => CountryRules.phoneError(number, country: country, countryName: country);

    test('a Pakistani country needs a Pakistani number', () {
      expect(check('0300 1234567', 'PK'), isNull);
      expect(check('+923001234567', 'PK'), isNull);
      expect(check('00923001234567', 'PK'), isNull);
      expect(check('+447911123456', 'PK'), contains('must start with +92'));
      expect(check('+92300123', 'PK'), contains('full Pakistani number'));
    });

    test('and another country refuses a Pakistani one', () {
      expect(check('03001234567', 'GB'), contains('must start with +44'));
      expect(check('+447911123456', 'GB'), isNull);
      expect(check('+14155550123', 'CA'), isNull); // shares +1 with the US
    });

    test('empty, no country, or a country without a code: only the general rule', () {
      expect(check('', 'PK'), isNull);
      expect(check('+447911123456', null), isNull);
      expect(check('+447911123456', 'AQ'), isNull);
      expect(check('12', null), isNotNull);
    });

    test('suggests the main language', () {
      expect(CountryRules.language('PK'), 'ur');
      expect(CountryRules.language('GB'), 'en');
      expect(CountryRules.language('CH'), isNull);
    });
  });

  testWidgets('the Me header reads "0 days" and shows a character without a photo', (tester) async {
    await tester.pumpWidget(const MaterialApp(
      home: Scaffold(body: ProfileHeader(name: 'Ayesha Khan', gender: Gender.female, levelBadge: 'Level 1', streak: 0, sessions: 0, exercises: 0)),
    ));
    await tester.pumpAndSettle();
    expect(find.text('0 days'), findsOneWidget);
    expect(find.text('0d'), findsNothing);
    expect(tester.widget<CharacterAvatar>(find.byType(CharacterAvatar)).gender, Gender.female);
    expect(daysLabel(1), '1 day');
  });

  testWidgets('no SOS before signing in', (tester) async {
    await tester.pumpWidget(const MaterialApp(home: SignInScreen()));
    await tester.pumpAndSettle();
    expect(find.byType(SosButton), findsNothing);
  });

  testWidgets('breathing: counts each phase down, pauses, and finishes', (tester) async {
    const pattern = BreathingPattern(title: 'Test', subtitle: '2 in · 2 out', totalSeconds: 6, inhale: 2, hold1: 0, exhale: 2, hold2: 0);
    await tester.pumpWidget(const MaterialApp(home: BreathingPlayerScreen(pattern: pattern)));
    await tester.pump(const Duration(milliseconds: 500));
    expect(find.text('Breathe in'), findsOneWidget);
    expect(find.text('2'), findsOneWidget);

    await tester.pump(const Duration(milliseconds: 2000));
    await tester.pump(const Duration(milliseconds: 600)); // label cross-fade
    expect(find.text('Breathe out'), findsOneWidget);

    await tester.tap(find.byIcon(Icons.pause_rounded));
    await tester.pump(const Duration(seconds: 10));
    await tester.pump(const Duration(milliseconds: 600));
    expect(find.text('Paused'), findsOneWidget);
    expect(find.text('Well done.'), findsNothing);

    await tester.tap(find.byIcon(Icons.play_arrow_rounded));
    for (var i = 0; i < 6; i++) {
      await tester.pump(const Duration(seconds: 1));
    }
    await tester.pumpAndSettle();
    expect(find.text('Well done.'), findsOneWidget);
  });
}
