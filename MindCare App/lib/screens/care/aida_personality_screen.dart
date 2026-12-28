import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../models/account_data.dart';
import '../../providers/aida_chat_provider.dart';
import '../../widgets/common/primary_button.dart';
import '../../widgets/common/skeleton.dart';

const _options = const [
  AidaPersonalityOption(
    name: 'Gentle',
    tagline: 'Soft, patient, never rushes you',
    description: 'Aida checks in slowly, uses warm language, and gives you space before offering suggestions. Good if directness feels like pressure.',
    icon: Icons.spa_outlined,
    color: Color(0xFF7CA891),
  ),
  AidaPersonalityOption(
    name: 'Direct',
    tagline: 'Clear, to the point, practical',
    description: 'Aida gets straight to what might help, with fewer check-in questions and more concrete next steps. Good if you prefer efficiency.',
    icon: Icons.bolt_outlined,
    color: Color(0xFFCB8B57),
  ),
  AidaPersonalityOption(
    name: 'Playful',
    tagline: 'Light, a little humor, still caring',
    description: 'Aida keeps things a little lighter when appropriate, without minimizing what you\'re going through. Good if heaviness feels like too much some days.',
    icon: Icons.emoji_emotions_outlined,
    color: Color(0xFFB85E4E),
  ),
  AidaPersonalityOption(
    name: 'Analytical',
    tagline: 'Structured, explains the \'why\'',
    description: 'Aida walks through the reasoning behind suggestions — what\'s happening physiologically, why an exercise helps. Good if understanding the mechanism helps you engage.',
    icon: Icons.insights_outlined,
    color: Color(0xFF6B6FC7),
  ),
];

class AidaPersonalityScreen extends StatefulWidget {
  const AidaPersonalityScreen({super.key});

  /// The backend's tone (gentle, direct…) as the option name (Gentle, Direct…).
  static String? toneLabel(String? tone) => tone == null || tone.isEmpty ? null : tone[0].toUpperCase() + tone.substring(1);

  @override
  State<AidaPersonalityScreen> createState() => _AidaPersonalityScreenState();
}

class _AidaPersonalityScreenState extends State<AidaPersonalityScreen> {
  String? _selected;
  bool _saving = false;
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) async {
      final chat = context.read<AidaChatProvider>();
      final error = await chat.loadTone();
      if (!mounted) return;
      setState(() => _loading = false);
      if (error != null) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(error.message)));
      } else {
        setState(() => _selected ??= AidaPersonalityScreen.toneLabel(chat.tone));
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final current = AidaPersonalityScreen.toneLabel(context.watch<AidaChatProvider>().tone);
    final hasChanged = _selected != null && _selected != current;

    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: Column(
          children: [
            Expanded(
              child: ListView(
                padding: const EdgeInsets.fromLTRB(24, 8, 24, 20),
                children: [
                  Row(
                    children: [
                      IconButton(
                        onPressed: () => Navigator.of(context).maybePop(),
                        icon: const Icon(Icons.chevron_left, color: AppColors.textDark),
                      ),
                      const Expanded(
                        child: Text(
                          'AIDA PERSONALITY',
                          textAlign: TextAlign.center,
                          style: TextStyle(letterSpacing: 1, color: AppColors.textLabel, fontWeight: FontWeight.w600, fontSize: 12),
                        ),
                      ),
                      const SizedBox(width: 48),
                    ],
                  ),
                  const SizedBox(height: 8),
                  Text('How should Aida talk with you?', style: AppTextStyles.heading(size: 24)),
                  const SizedBox(height: 8),
                  Text('You can change this anytime. It only changes tone, never the care itself.', style: AppTextStyles.body()),
                  const SizedBox(height: 20),
                  if (current == null && _loading)
                    Shimmer(
                      child: Column(
                        children: [
                          for (final _ in _options)
                            const Padding(padding: EdgeInsets.only(bottom: 12), child: SkeletonBox(height: 112, radius: 20)),
                        ],
                      ),
                    )
                  else
                    ..._options.map((option) {
                    final isSelected = _selected == option.name;
                    return GestureDetector(
                      onTap: () => setState(() => _selected = option.name),
                      child: Container(
                        margin: const EdgeInsets.only(bottom: 12),
                        padding: const EdgeInsets.all(16),
                        decoration: BoxDecoration(
                          color: Colors.white,
                          borderRadius: BorderRadius.circular(20),
                          border: Border.all(color: isSelected ? AppColors.textDark : Colors.transparent, width: 1.6),
                        ),
                        child: Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Container(
                              width: 44,
                              height: 44,
                              decoration: BoxDecoration(color: option.color.withOpacity(0.15), borderRadius: BorderRadius.circular(14)),
                              child: Icon(option.icon, color: option.color, size: 22),
                            ),
                            const SizedBox(width: 14),
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Row(
                                    children: [
                                      Text(option.name, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15, color: AppColors.textDark)),
                                      if (option.name == current) ...[
                                        const SizedBox(width: 8),
                                        Container(
                                          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                                          decoration: BoxDecoration(color: const Color(0xFFDCEAE2), borderRadius: BorderRadius.circular(10)),
                                          child: const Text('CURRENT', style: TextStyle(fontSize: 9, fontWeight: FontWeight.w700, color: AppColors.progressActive)),
                                        ),
                                      ],
                                    ],
                                  ),
                                  const SizedBox(height: 3),
                                  Text(option.tagline, style: const TextStyle(fontSize: 12, color: AppColors.textMuted, fontWeight: FontWeight.w600)),
                                  const SizedBox(height: 6),
                                  Text(option.description, style: const TextStyle(fontSize: 12.5, color: AppColors.textMuted, height: 1.4)),
                                ],
                              ),
                            ),
                            const SizedBox(width: 8),
                            Container(
                              width: 22,
                              height: 22,
                              margin: const EdgeInsets.only(top: 2),
                              decoration: BoxDecoration(
                                shape: BoxShape.circle,
                                color: isSelected ? AppColors.textDark : Colors.transparent,
                                border: isSelected ? null : Border.all(color: AppColors.border, width: 1.5),
                              ),
                              child: isSelected ? const Icon(Icons.check, size: 14, color: Colors.white) : null,
                            ),
                          ],
                        ),
                      ),
                    );
                  }),
                ],
              ),
            ),
            Padding(
              padding: const EdgeInsets.fromLTRB(24, 0, 24, 20),
              child: PrimaryButton(
                label: hasChanged ? 'Save' : 'No changes to save',
                icon: null,
                loading: _saving,
                onPressed: !hasChanged
                    ? null
                    : () async {
                        setState(() => _saving = true);
                        final error = await context.read<AidaChatProvider>().saveTone(_selected!.toLowerCase());
                        if (!mounted || !context.mounted) return;
                        setState(() => _saving = false);
                        if (error != null) {
                          ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(error.message)));
                          return;
                        }
                        Navigator.of(context).maybePop();
                      },
              ),
            ),
          ],
        ),
      ),
    );
  }
}