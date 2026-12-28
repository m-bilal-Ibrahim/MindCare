import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:provider/provider.dart';

import 'package:mindcare_mobile/providers/account_provider.dart';
import 'package:mindcare_mobile/providers/aida_chat_provider.dart';
import 'package:mindcare_mobile/providers/care_plan_provider.dart';
import 'package:mindcare_mobile/providers/checkin_provider.dart';
import 'package:mindcare_mobile/providers/circles_provider.dart';
import 'package:mindcare_mobile/providers/community_provider.dart';
import 'package:mindcare_mobile/providers/journal_provider.dart';
import 'package:mindcare_mobile/providers/motivation_provider.dart';
import 'package:mindcare_mobile/providers/notifications_provider.dart';
import 'package:mindcare_mobile/providers/outings_provider.dart';
import 'package:mindcare_mobile/providers/premium_provider.dart';
import 'package:mindcare_mobile/providers/profile_provider.dart';
import 'package:mindcare_mobile/providers/program_provider.dart';
import 'package:mindcare_mobile/providers/settings_provider.dart';
import 'package:mindcare_mobile/providers/therapy_provider.dart';
import 'package:mindcare_mobile/providers/user_session_provider.dart';
import 'package:mindcare_mobile/providers/wellness_provider.dart';
import 'package:mindcare_mobile/screens/home/home_shell.dart';
import 'package:mindcare_mobile/widgets/common/sos_button.dart';
import 'package:mindcare_mobile/widgets/home/home_action_cards.dart';
import 'package:mindcare_mobile/widgets/home/home_tab_skeleton.dart';

void main() {
  for (final (width, scale) in const [(320.0, 1.0), (390.0, 1.0), (360.0, 1.6)]) {
    testWidgets('Breathe, Reflect and Wellness stay on one line ($width wide, text x$scale)', (tester) async {
      tester.view.physicalSize = Size(width, 800);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      await tester.pumpWidget(MaterialApp(
        home: MediaQuery(
          data: MediaQueryData(size: Size(width, 800), textScaler: TextScaler.linear(scale)),
          child: const Scaffold(body: Padding(padding: EdgeInsets.symmetric(horizontal: 24), child: ActionPillRow())),
        ),
      ));
      for (final label in ['Breathe', 'Reflect', 'Wellness']) {
        final text = tester.renderObject<RenderBox>(find.text(label));
        expect(text.size.height, lessThan(14 * scale * 2), reason: '$label wrapped');
      }
      expect(tester.takeException(), isNull);
    });
  }

  testWidgets('tabs show a skeleton while the account loads, for 3 seconds at most, SOS still there', (tester) async {
    tester.view.physicalSize = const Size(1200, 2600);
    tester.view.devicePixelRatio = 3;
    addTearDown(tester.view.reset);
    // Nobody is signed in on the real token store.
    tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
      const MethodChannel('plugins.it_nomads.com/flutter_secure_storage'),
      (_) async => null,
    );
    // A profile request that is never answered.
    final profile = ProfileProvider()..profile = const Loadable(loading: true);

    await tester.pumpWidget(MultiProvider(
      providers: [
        ChangeNotifierProvider(create: (_) => UserSessionProvider()),
        ChangeNotifierProvider(create: (_) => CheckinProvider()),
        ChangeNotifierProvider(create: (_) => TherapyProvider()),
        ChangeNotifierProvider(create: (_) => ProgramProvider()),
        ChangeNotifierProvider(create: (_) => CommunityProvider()),
        ChangeNotifierProvider(create: (_) => AccountProvider()),
        ChangeNotifierProvider(create: (_) => NotificationsProvider()),
        ChangeNotifierProvider(create: (_) => SettingsProvider()),
        ChangeNotifierProvider(create: (_) => PremiumProvider()),
        ChangeNotifierProvider(create: (_) => JournalProvider()),
        ChangeNotifierProvider(create: (_) => OutingsProvider()),
        ChangeNotifierProvider(create: (_) => MotivationProvider()),
        ChangeNotifierProvider(create: (_) => WellnessProvider()),
        ChangeNotifierProvider.value(value: profile),
        ChangeNotifierProvider(create: (_) => CirclesProvider()),
        ChangeNotifierProvider(create: (_) => AidaChatProvider()),
        ChangeNotifierProvider(create: (_) => CarePlanProvider()),
      ],
      child: const MaterialApp(home: HomeShell()),
    ));
    await tester.pump(const Duration(milliseconds: 500));
    expect(find.byType(HomeTabSkeleton), findsOneWidget);
    expect(find.byType(SosButton), findsWidgets);

    await tester.pump(HomeShell.maxSkeleton);
    await tester.pump(const Duration(seconds: 1));
    expect(find.byType(HomeTabSkeleton), findsNothing);
  });
}
