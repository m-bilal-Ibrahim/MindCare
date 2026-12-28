import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/date_labels.dart';
import '../../providers/checkin_provider.dart';
import '../../providers/journal_provider.dart';
import '../../core/utils/app_feedback.dart';
import '../../widgets/common/primary_button.dart';
import '../../widgets/common/sos_button.dart';

/// A selectable mood swatch.
class _MoodDot extends StatelessWidget {
  const _MoodDot({required this.label, required this.color, required this.selected, required this.onTap});
  final String label;
  final Color color;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      button: true,
      selected: selected,
      child: GestureDetector(
        onTap: onTap,
        child: Column(
          children: [
            Container(
              width: 46,
              height: 46,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                border: selected ? Border.all(color: AppColors.textDark, width: 2.5) : null,
                gradient: LinearGradient(
                  begin: Alignment.topLeft,
                  end: Alignment.bottomRight,
                  colors: [Color.lerp(color, Colors.white, 0.4)!, color],
                ),
              ),
            ),
            const SizedBox(height: 6),
            Text(label, style: TextStyle(fontSize: 12, color: AppColors.textDark, fontWeight: selected ? FontWeight.w700 : FontWeight.w400)),
          ],
        ),
      ),
    );
  }
}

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
    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: Stack(
          children: [
            ListView(
              padding: const EdgeInsets.fromLTRB(24, 8, 24, 130),
              children: [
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
                      _MoodDot(
                        label: mood.label,
                        color: mood.color,
                        selected: _mood == mood.id,
                        onTap: () => setState(() => _mood = _mood == mood.id ? null : mood.id),
                      ),
                  ],
                ),
                const SizedBox(height: 22),
                Container(
                  padding: const EdgeInsets.fromLTRB(18, 6, 18, 6),
                  decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(18)),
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
              ],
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
