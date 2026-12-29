import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:mindcare_mobile/core/services/api_client.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:provider/provider.dart';

import 'package:mindcare_mobile/models/premium_data.dart';
import 'package:mindcare_mobile/providers/checkin_provider.dart';
import 'package:mindcare_mobile/providers/journal_provider.dart';
import 'package:mindcare_mobile/providers/outings_provider.dart';
import 'package:mindcare_mobile/providers/premium_provider.dart';
import 'package:mindcare_mobile/screens/premium/journal_screen.dart';
import 'package:mindcare_mobile/screens/premium/outings_screen.dart';
import 'package:mindcare_mobile/screens/premium/premium_screen.dart';

Widget _wrap(Widget child, {PremiumProvider? premium, JournalProvider? journal, OutingsProvider? outings}) => MultiProvider(
      providers: [
        ChangeNotifierProvider(create: (_) => premium ?? PremiumProvider()),
        ChangeNotifierProvider(create: (_) => journal ?? JournalProvider()),
        ChangeNotifierProvider(create: (_) => outings ?? OutingsProvider()),
        ChangeNotifierProvider(create: (_) => CheckinProvider()),
      ],
      child: MaterialApp(home: child),
    );

void _phone(WidgetTester tester) {
  tester.view.physicalSize = const Size(1500, 2700);
  tester.view.devicePixelRatio = 3;
  addTearDown(tester.view.reset);
}


/// An empty journal that accepts one entry.
MockClient _backend() => MockClient((request) async {
      if (request.method == 'GET') return http.Response(jsonEncode({'results': []}), 200);
      final sent = jsonDecode(request.body) as Map<String, dynamic>;
      return http.Response(jsonEncode({'id': 1, 'created_at': '2026-12-27T10:00:00Z', ...sent}), 201);
    });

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

void main() {
  testWidgets('The journal loads from the backend and saves a new entry', (tester) async {
    _phone(tester);
    final journal = JournalProvider(ApiClient(client: _backend(), tokens: _Tokens()));
    await tester.pumpWidget(_wrap(const JournalScreen(), premium: PremiumProvider()..setPremium(true), journal: journal));
    await tester.pumpAndSettle();
    expect(find.text('No entries yet'), findsOneWidget);

    await tester.tap(find.text('New entry'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField).at(0), 'Monday');
    await tester.enterText(find.byType(TextField).at(1), 'Long day, but the walk helped.');
    await tester.tap(find.text('Save entry'));
    await tester.pumpAndSettle();

    expect(journal.entries.single.title, 'Monday');
    expect(find.text('Long day, but the walk helped.'), findsOneWidget);
  });

  testWidgets('Without Premium the journal is locked and loads nothing', (tester) async {
    _phone(tester);
    var requests = 0;
    final client = MockClient((_) async {
      requests++;
      return http.Response(jsonEncode({'results': []}), 200);
    });
    await tester.pumpWidget(_wrap(const JournalScreen(), journal: JournalProvider(ApiClient(client: client, tokens: _Tokens()))));
    await tester.pumpAndSettle();

    expect(find.text('See Premium'), findsOneWidget);
    expect(find.text('New entry'), findsNothing);
    expect(requests, 0);
  });

  testWidgets('Premium page says coming soon and asks for no card', (tester) async {
    _phone(tester);
    final premium = PremiumProvider();
    await tester.pumpWidget(_wrap(const PremiumScreen(), premium: premium));

    expect(find.text('Patient Journal'), findsOneWidget);
    expect(find.text('Outing activities'), findsOneWidget);
    expect(find.widgetWithText(ElevatedButton, 'Coming soon'), findsOneWidget);
    expect(find.textContaining('Rs 1,500'), findsNothing);
    expect(find.textContaining('trial'), findsNothing);

    await tester.tap(find.widgetWithText(ElevatedButton, 'Coming soon'));
    await tester.pumpAndSettle();
    expect(find.byType(PremiumScreen), findsOneWidget);
    expect(premium.isPremium, isFalse);
  });

  testWidgets('Outings shows an empty state, then offered outings', (tester) async {
    _phone(tester);
    final premium = (PremiumProvider()..setPremium(true));
    final outings = OutingsProvider();
    await tester.pumpWidget(_wrap(const OutingsScreen(), premium: premium, outings: outings));

    expect(find.text('No outings offered yet'), findsOneWidget);

    outings.setAvailable([
      Outing(
        id: 'o1',
        type: OutingType.walk,
        companionName: 'Sana',
        area: 'Lake View Park',
        startsAt: DateTime.now().add(const Duration(days: 1)),
        durationMinutes: 45,
      ),
    ]);
    await tester.pump();

    expect(find.text('Walk with Sana'), findsOneWidget);

    await tester.tap(find.text('Coffee'));
    await tester.pump();
    expect(find.text('Nothing like this yet'), findsOneWidget);
  });

  group('OutingsProvider', () {
    final outing = Outing(
      id: 'o1',
      type: OutingType.coffee,
      companionName: 'Ali',
      area: 'F-7 Markaz',
      startsAt: DateTime.now().add(const Duration(hours: 5)),
      durationMinutes: 60,
    );

    test('requesting moves an outing out of the offered list', () {
      final p = OutingsProvider()..setAvailable([outing]);
      p.requestOuting(outing);
      expect(p.available, isEmpty);
      expect(p.bookingFor('o1')!.status, OutingStatus.requested);
    });

    test('ratings are kept between 1 and 5', () {
      final p = OutingsProvider()..setBookings([OutingBooking(outing: outing, status: OutingStatus.completed)]);
      p.rate('o1', 9, feedback: 'Lovely');
      expect(p.bookingFor('o1')!.rating, 5);
      expect(p.bookingFor('o1')!.feedback, 'Lovely');
    });
  });
}
