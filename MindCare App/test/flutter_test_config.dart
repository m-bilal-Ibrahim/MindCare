import 'dart:async';

import 'package:mindcare_mobile/widgets/motion/motion.dart';

/// Runs before every test file: motion off, so screens settle and no
/// animation timers are left pending. test/motion_test.dart turns it on.
Future<void> testExecutable(FutureOr<void> Function() testMain) async {
  Motion.enabled = false;
  await testMain();
}
