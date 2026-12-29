import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mindcare_mobile/providers/checkin_provider.dart';
import 'package:mindcare_mobile/providers/circles_provider.dart';
import 'package:mindcare_mobile/providers/premium_provider.dart';
import 'package:mindcare_mobile/providers/profile_provider.dart';
import 'package:mindcare_mobile/providers/therapy_provider.dart';
import 'package:mindcare_mobile/providers/user_session_provider.dart';
import 'package:mindcare_mobile/screens/home/circles_screen.dart';
import 'package:mindcare_mobile/screens/home/profile_screen.dart';
import 'package:provider/provider.dart';

void main() {
  testWidgets('Features without a backend are not on Me or Circles', (tester) async {
    tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(const MethodChannel('plugins.it_nomads.com/flutter_secure_storage'), (_) async => null);
    tester.view.physicalSize = const Size(400, 4000);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    Widget wrap(Widget page) => MultiProvider(
          providers: [
            ChangeNotifierProvider(create: (_) => UserSessionProvider()),
            ChangeNotifierProvider(create: (_) => ProfileProvider()),
            ChangeNotifierProvider(create: (_) => TherapyProvider()),
            ChangeNotifierProvider(create: (_) => PremiumProvider()),
            ChangeNotifierProvider(create: (_) => CheckinProvider()),
            ChangeNotifierProvider(create: (_) => CirclesProvider()),
          ],
          child: MaterialApp(home: page),
        );

    await tester.pumpWidget(wrap(const ProfileScreen()));
    await tester.pump(const Duration(seconds: 1));
    expect(find.text('Wearables'), findsOneWidget);
    expect(find.text('MindCare Premium'), findsNothing);
    expect(find.text('Outing activities'), findsNothing);

    await tester.pumpWidget(wrap(const CirclesScreen()));
    await tester.pump(const Duration(seconds: 1));
    expect(find.text('YOUR CIRCLES'), findsOneWidget);
    expect(find.text('Need to talk to someone?'), findsNothing);
  });
}
