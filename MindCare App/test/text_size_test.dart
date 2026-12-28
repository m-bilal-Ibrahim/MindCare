import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:provider/provider.dart';

import 'package:mindcare_mobile/providers/settings_provider.dart';
import 'package:mindcare_mobile/widgets/settings/text_size_dialog.dart';

void main() {
  testWidgets('the pop-up changes the size, remembers it and closes', (tester) async {
    final stored = <String, String>{};
    tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(const MethodChannel('plugins.it_nomads.com/flutter_secure_storage'), (call) async {
      final args = (call.arguments as Map).cast<String, dynamic>();
      if (call.method == 'write') stored[args['key'] as String] = args['value'] as String;
      return call.method == 'read' ? stored[args['key']] : null;
    });
    tester.view.physicalSize = const Size(320, 640);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);

    final settings = SettingsProvider();
    await tester.pumpWidget(ChangeNotifierProvider.value(
      value: settings,
      child: MaterialApp(home: Builder(builder: (context) => TextButton(onPressed: () => showTextSizeDialog(context), child: const Text('Open')))),
    ));
    await tester.tap(find.text('Open'));
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.text('Large'));
    await tester.tap(find.text('Large'));
    await tester.pumpAndSettle();
    expect(settings.textScale, 1.15);

    await tester.ensureVisible(find.text('Done'));
    await tester.tap(find.text('Done'));
    await tester.pumpAndSettle();
    expect(find.text('Text size'), findsNothing);

    final nextLaunch = SettingsProvider();
    await nextLaunch.loadTextSize();
    expect(nextLaunch.textSizeIndex, 2);
  });
}
