import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../providers/settings_provider.dart';
import '../common/primary_button.dart';
import '../motion/motion.dart';

/// Pop-up to pick the app's text size. The whole app follows at once, so the
/// sample shows the real result.
Future<void> showTextSizeDialog(BuildContext context) => showGeneralDialog<void>(
      context: context,
      barrierDismissible: true,
      barrierLabel: 'Close',
      barrierColor: AppColors.primaryDark.withValues(alpha: 0.45),
      transitionDuration: const Duration(milliseconds: 380),
      transitionBuilder: (context, a, _, child) => Motion.reduced(context)
          ? child
          : FadeTransition(
              opacity: CurvedAnimation(parent: a, curve: const Interval(0, 0.6)),
              child: ScaleTransition(scale: Tween(begin: 0.88, end: 1.0).animate(CurvedAnimation(parent: a, curve: Curves.easeOutBack)), child: child),
            ),
      pageBuilder: (_, __, ___) => const _TextSizeDialog(),
    );

class _TextSizeDialog extends StatelessWidget {
  const _TextSizeDialog();

  @override
  Widget build(BuildContext context) {
    final settings = context.watch<SettingsProvider>();
    final at = settings.textSizeIndex;
    return Dialog(
      backgroundColor: AppColors.background,
      insetPadding: const EdgeInsets.symmetric(horizontal: 28, vertical: 24),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(28)),
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 360),
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(22),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text('Text size', style: AppTextStyles.heading(size: 24)),
              const SizedBox(height: 4),
              Text('Changes the text everywhere in the app.', textAlign: TextAlign.center, style: AppTextStyles.body(size: 13)),
              const SizedBox(height: 18),
              AnimatedSize(
                duration: const Duration(milliseconds: 260),
                curve: Motion.easeOut,
                child: Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(18),
                  decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(20)),
                  child: Column(
                    children: [
                      Text('How are you arriving into the day?', textAlign: TextAlign.center, style: AppTextStyles.heading(size: 19)),
                      const SizedBox(height: 6),
                      Text('This is how your messages and pages will read.', textAlign: TextAlign.center, style: AppTextStyles.body(size: 14)),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 14),
              Row(
                children: [
                  for (var i = 0; i < SettingsProvider.textSizeLabels.length; i++) ...[
                    if (i > 0) const SizedBox(width: 10),
                    Expanded(
                      child: Semantics(
                        button: true,
                        selected: i == at,
                        child: PressScale(
                          radius: 18,
                          onTap: () => settings.setTextSizeIndex(i),
                          child: AnimatedContainer(
                            duration: const Duration(milliseconds: 280),
                            curve: Motion.easeOut,
                            height: 92,
                            decoration: BoxDecoration(
                              gradient: LinearGradient(
                                begin: Alignment.topLeft,
                                end: Alignment.bottomRight,
                                colors: i == at ? const [AppColors.progressActive, AppColors.primaryDark] : const [Colors.white, Colors.white],
                              ),
                              borderRadius: BorderRadius.circular(18),
                            ),
                            // Fixed sizes: these three show the choice itself.
                            child: MediaQuery.withNoTextScaling(
                              child: Column(
                                mainAxisAlignment: MainAxisAlignment.center,
                                children: [
                                  SizedBox(
                                    height: 40,
                                    child: Center(
                                      child: Text('Aa', style: AppTextStyles.heading(size: 19.0 + i * 6).copyWith(color: i == at ? Colors.white : AppColors.textDark)),
                                    ),
                                  ),
                                  const SizedBox(height: 4),
                                  Text(
                                    SettingsProvider.textSizeLabels[i],
                                    style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: i == at ? Colors.white : AppColors.textMuted),
                                  ),
                                ],
                              ),
                            ),
                          ),
                        ),
                      ),
                    ),
                  ],
                ],
              ),
              const SizedBox(height: 18),
              PrimaryButton(label: 'Done', icon: Icons.check, onPressed: () => Navigator.of(context).pop()),
            ],
          ),
        ),
      ),
    );
  }
}
