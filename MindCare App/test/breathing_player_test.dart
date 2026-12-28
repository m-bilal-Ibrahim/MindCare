import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:mindcare_mobile/models/breathing_data.dart';
import 'package:mindcare_mobile/screens/care/breathing_player_screen.dart';
import 'package:mindcare_mobile/widgets/motion/motion.dart';

void main() {
  testWidgets('the breathing player counts through a cycle and closes cleanly', (tester) async {
    tester.view.physicalSize = const Size(1200, 2600);
    tester.view.devicePixelRatio = 3;
    addTearDown(tester.view.reset);
    Motion.enabled = true; // off for other tests; this one is about the animation
    addTearDown(() => Motion.enabled = false);

    await tester.pumpWidget(MaterialApp(
      home: Builder(
        builder: (context) => TextButton(
          onPressed: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => const BreathingPlayerScreen(pattern: BreathingPattern.quickBreath))),
          child: const Text('open'),
        ),
      ),
    ));
    await tester.tap(find.text('open'));

    // Small frames, so the countdown's number change is caught half way.
    for (var i = 0; i < 200; i++) {
      await tester.pump(const Duration(milliseconds: 50));
      expect(tester.takeException(), isNull, reason: 'frame $i');
    }

    await tester.tap(find.byTooltip('Close'));
    for (var i = 0; i < 30; i++) {
      await tester.pump(const Duration(milliseconds: 50));
      expect(tester.takeException(), isNull, reason: 'closing, frame $i');
    }
  });
}
