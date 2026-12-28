import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../widgets/motion/motion.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/date_labels.dart';
import '../../providers/checkin_provider.dart';
import '../../providers/journal_provider.dart';
import '../../core/utils/app_feedback.dart';
import '../../widgets/common/primary_button.dart';
import '../../widgets/common/sos_button.dart';

class JournalEditorScreen extends StatefulWidget {
  const JournalEditorScreen({super.key});

  @override
  State<JournalEditorScreen> createState() => _JournalEditorScreenState();
}

class _JournalEditorScreenState extends State<JournalEditorScreen> {
  final _title = TextEditingController();
  final _body = TextEditingController();
  bool _saving = false;
  String? _mood;

  @override
  void dispose() {
    _title.dispose();
    _body.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    final body = _body.text.trim();
    final title = _title.text.trim();
    final problem = body.length < 10 || body.length > 10000
        ? 'Entry must be between 10 and 10000 characters.'
        : title.isNotEmpty && (title.length < 3 || title.length > 120)
            ? 'Title must be between 3 and 120 characters.'
            : null;
    if (problem != null) return showMessage(context, problem);
    setState(() => _saving = true);
    final navigator = Navigator.of(context);
    final journal = context.read<JournalProvider>();
    final ok = await runAction(context, () => journal.addEntry(body: body, title: title, mood: _mood == null ? null : CheckinProvider.moodValue(_mood!)), success: 'Saved to your journal.');
    if (!mounted) return;
    if (ok) {
      navigator.pop();
    } else {
      setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final moodColor = CheckinProvider.dailyMoods.where((m) => m.id == _mood).firstOrNull?.color ?? AppColors.progressActive;
    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: Stack(
          children: [
            ListView(
              padding: const EdgeInsets.fromLTRB(24, 8, 24, 130),
              children: cascade([
                Row(
                  children: [
                    IconButton(
                      onPressed: () => Navigator.of(context).maybePop(),
                      icon: const Icon(Icons.close, color: AppColors.textDark),
                    ),
                    const Expanded(
                      child: Text(
                        'NEW ENTRY',
                        textAlign: TextAlign.center,
                        style: TextStyle(letterSpacing: 1, color: AppColors.textLabel, fontWeight: FontWeight.w600, fontSize: 12),
                      ),
                    ),
                    const SizedBox(width: 48),
                  ],
                ),
                const SizedBox(height: 8),
                Text(DateLabels.long(DateTime.now()).toUpperCase(), style: AppTextStyles.label()),
                const SizedBox(height: 6),
                Text.rich(
                  TextSpan(
                    style: AppTextStyles.heading(size: 28),
                    children: [
                      const TextSpan(text: "What's on "),
                      TextSpan(text: 'your mind?', style: AppTextStyles.heading(size: 28, style: FontStyle.italic)),
                    ],
                  ),
                ),
                const SizedBox(height: 22),
                Text('HOW ARE YOU FEELING?', style: AppTextStyles.label()),
                const SizedBox(height: 12),
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    for (final mood in CheckinProvider.dailyMoods)
                      Semantics(
                        button: true,
                        selected: _mood == mood.id,
                        child: PressScale(
                          wash: false,
                          tint: mood.color,
                          onTap: () => setState(() => _mood = _mood == mood.id ? null : mood.id),
                          child: Column(
                            children: [
                              MoodOrb(color: mood.color, selected: _mood == mood.id, phase: CheckinProvider.dailyMoods.indexOf(mood)),
                              const SizedBox(height: 8),
                              Text(mood.label, style: TextStyle(fontSize: 12, color: AppColors.textDark, fontWeight: _mood == mood.id ? FontWeight.w700 : FontWeight.w500)),
                            ],
                          ),
                        ),
                      ),
                  ],
                ),
                const SizedBox(height: 22),
                // The page takes on a hint of the chosen mood.
                AnimatedContainer(
                  duration: const Duration(milliseconds: 450),
                  curve: Motion.easeOut,
                  padding: const EdgeInsets.fromLTRB(18, 6, 18, 6),
                  decoration: BoxDecoration(
                    color: Colors.white,
                    borderRadius: BorderRadius.circular(18),
                    border: Border.all(color: moodColor.withValues(alpha: _mood == null ? 0 : 0.5), width: 1.5),
                    boxShadow: [BoxShadow(color: moodColor.withValues(alpha: _mood == null ? 0 : 0.22), blurRadius: 24, offset: const Offset(0, 8))],
                  ),
                  child: Column(
                    children: [
                      TextField(
                        controller: _title,
                        textCapitalization: TextCapitalization.sentences,
                        style: AppTextStyles.heading(size: 19),
                        decoration: InputDecoration(
                          hintText: 'Title (optional)',
                          hintStyle: AppTextStyles.heading(size: 19).copyWith(color: AppColors.textLabel),
                          border: InputBorder.none,
                          contentPadding: const EdgeInsets.symmetric(vertical: 14),
                        ),
                      ),
                      const Divider(height: 1, color: AppColors.border),
                      TextField(
                        controller: _body,
                        minLines: 8,
                        maxLines: null,
                        textCapitalization: TextCapitalization.sentences,
                        style: AppTextStyles.body(color: AppColors.textDark),
                        decoration: InputDecoration(
                          hintText: 'Start writing. No one will grade this.',
                          hintStyle: AppTextStyles.body(),
                          border: InputBorder.none,
                          contentPadding: const EdgeInsets.symmetric(vertical: 14),
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 14),
                const Material(
                  color: AppColors.cardBackground,
                  borderRadius: BorderRadius.all(Radius.circular(18)),
                  child: SwitchListTile(
                    secondary: Icon(Icons.visibility_outlined, size: 18, color: AppColors.textDark),
                    title: Text('Share with my therapist', style: TextStyle(fontWeight: FontWeight.w600, color: AppColors.textDark)),
                    subtitle: Text('Not available yet. Only you can read it.'),
                    value: false,
                    onChanged: null,
                  ),
                ),
              ]),
            ),
            Positioned(
              left: 24,
              right: 24,
              bottom: 16,
              child: Row(
                children: [
                  Expanded(child: PrimaryButton(label: 'Save entry', icon: Icons.check, loading: _saving, onPressed: _save)),
                  const SizedBox(width: 12),
                  const SosButton(),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
