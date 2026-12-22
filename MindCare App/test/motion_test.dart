import 'package:flutter/gestures.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:mindcare_mobile/widgets/motion/motion.dart';

Widget _app(Widget child, {bool reduce = false}) => MaterialApp(
      home: MediaQuery(
        data: MediaQueryData(disableAnimations: reduce),
        child: Scaffold(body: Center(child: child)),
      ),
    );

void main() {
  setUp(() => Motion.enabled = true);
  tearDown(() => Motion.enabled = false);

  testWidgets('Reveal fades in, then shows fully', (tester) async {
    await tester.pumpWidget(_app(const Reveal(child: Text('Hello'))));
    double opacity() => tester.widget<FadeTransition>(find.ancestor(of: find.text('Hello'), matching: find.byType(FadeTransition)).first).opacity.value;
    await tester.pump(const Duration(milliseconds: 50));
    expect(opacity(), lessThan(1));
    await tester.pumpAndSettle();
    expect(opacity(), 1);
  });

  testWidgets('looping motion runs, and stops when the phone asks for less motion', (tester) async {
    Widget kit() => const Column(children: [
          RippleRings(color: Colors.green, child: SizedBox(width: 10, height: 10)),
          HeartbeatBars(color: Colors.red),
          OrbitDots(colors: [Colors.blue], child: SizedBox(width: 10, height: 10)),
        ]);
    await tester.pumpWidget(_app(kit()));
    await tester.pump(const Duration(seconds: 1));
    expect(tester.binding.transientCallbackCount, greaterThan(0));

    await tester.pumpWidget(_app(kit(), reduce: true));
    await tester.pump(const Duration(seconds: 5)); // lets the staggered starts' timers run out
    await tester.pumpAndSettle(); // settles: nothing loops any more
    expect(tester.binding.transientCallbackCount, 0);
  });

  testWidgets('CountUp ends on the real number', (tester) async {
    await tester.pumpWidget(_app(const CountUp(value: 72, style: null)));
    await tester.pump(const Duration(milliseconds: 100));
    expect(find.text('72'), findsNothing);
    await tester.pumpAndSettle();
    expect(find.text('72'), findsOneWidget);
  });

  testWidgets('PressScale shrinks while pressed and still taps', (tester) async {
    var taps = 0;
    await tester.pumpWidget(_app(PressScale(onTap: () => taps++, child: const SizedBox(width: 80, height: 40, child: Text('Card')))));
    final gesture = await tester.startGesture(tester.getCenter(find.text('Card')));
    await tester.pump(const Duration(milliseconds: 120));
    expect(tester.widget<AnimatedScale>(find.byType(AnimatedScale)).scale, lessThan(1));
    await gesture.up();
    await tester.pumpAndSettle();
    expect(taps, 1);
    expect(tester.widget<AnimatedScale>(find.byType(AnimatedScale)).scale, 1);
  });

  testWidgets('hover lifts the card and washes it in the theme colour', (tester) async {
    await tester.pumpWidget(_app(const PressScale(child: SizedBox(width: 80, height: 40, child: Text('Card')))));
    double scale() => tester.widget<AnimatedScale>(find.byType(AnimatedScale)).scale;
    expect(scale(), 1);

    final mouse = await tester.createGesture(kind: PointerDeviceKind.mouse);
    await mouse.addPointer(location: Offset.zero);
    addTearDown(mouse.removePointer);
    await mouse.moveTo(tester.getCenter(find.text('Card')));
    await tester.pumpAndSettle();
    expect(scale(), greaterThan(1));
    final washes = tester.widgetList<AnimatedContainer>(find.byType(AnimatedContainer)).map((c) => (c.decoration as BoxDecoration?)?.color).whereType<Color>();
    expect(washes.any((c) => c.a > 0), isTrue);

    await mouse.moveTo(const Offset(-50, -50));
    await tester.pumpAndSettle();
    expect(scale(), 1);
  });
}
