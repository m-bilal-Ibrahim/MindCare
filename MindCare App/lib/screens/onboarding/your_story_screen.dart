import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../providers/onboarding_provider.dart';
import '../../providers/profile_provider.dart';
import '../../core/services/api_client.dart';
import '../../core/utils/validators.dart';
import '../../models/profile_data.dart';
import '../../widgets/common/primary_button.dart';
import '../../widgets/common/skeleton.dart';
import '../../widgets/common/step_progress_bar.dart';
import '../../widgets/motion/motion.dart';
import '../../widgets/onboarding/selectable_chip.dart';
import '../../widgets/onboarding/signup_band.dart';
import '../../widgets/profile/profile_widgets.dart' show ChoicePill, profileInputDecoration;

class YourStoryScreen extends StatefulWidget {
  const YourStoryScreen({super.key});

  @override
  State<YourStoryScreen> createState() => _YourStoryScreenState();
}

class _YourStoryScreenState extends State<YourStoryScreen> {
  late final _notes = TextEditingController(text: context.read<OnboardingProvider>().data.historyNotes);
  List<RefItem>? _topics;
  String? _topicsError;
  bool _submitting = false;
  String? _saveError;

  @override
  void initState() {
    super.initState();
    _loadTopics();
  }

  @override
  void dispose() {
    _notes.dispose();
    super.dispose();
  }

  Future<void> _loadTopics() async {
    setState(() => _topicsError = null);
    try {
      final topics = await context.read<ProfileProvider>().specializations();
      if (mounted) setState(() => _topics = topics);
    } on ApiException catch (e) {
      if (mounted) setState(() => _topicsError = e.message);
    }
  }

  String? get _notesError => Validators.freeText(_notes.text, label: 'Notes', min: 10, max: 1000);

  /// The history is only asked here, so a failed save keeps the patient on
  /// this page to try again (or to go on without it).
  Future<void> _finishSetup() async {
    if (_notesError != null) return;
    final data = context.read<OnboardingProvider>().data;
    final notes = Validators.normalizeMultiline(_notes.text);
    final skippedAll = data.concerns.isEmpty && data.therapistHistory == null && data.diagnosis == null && data.medication == null && notes.isEmpty;
    if (!skippedAll) {
      setState(() {
        _submitting = true;
        _saveError = null;
      });
      final error = await context.read<ProfileProvider>().saveHistory(MentalHealthHistory(
            concerns: [for (final code in data.concerns) RefItem(code: code, name: code)],
            previousDiagnosis: data.diagnosis,
            currentMedication: data.medication,
            previousTherapy: switch (data.therapistHistory) { null => null, 'Never' => HistoryAnswer.no, _ => HistoryAnswer.yes },
            notes: notes,
          ));
      if (!mounted) return;
      if (error != null) {
        return setState(() {
          _submitting = false;
          _saveError = error.fieldErrors.values.firstOrNull ?? error.message;
        });
      }
    }
    _goHome();
  }

  void _goHome() {
    context.read<OnboardingProvider>().clearHistory();
    Navigator.of(context).pushNamedAndRemoveUntil('/home', (route) => false);
  }

  Widget _question(String label, HistoryAnswer? value, ValueChanged<HistoryAnswer?> onChanged) => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      Text(label, style: AppTextStyles.label()),
      const SizedBox(height: 10),
      Wrap(
        spacing: 8,
        runSpacing: 8,
        children: [for (final o in HistoryAnswer.values) ChoicePill(label: o.label, selected: value == o, onTap: () => onChanged(value == o ? null : o))],
      ),
      const SizedBox(height: 22),
    ],
  );

  /// Continue stays pinned at the bottom (like the web sign-up), over a
  /// soft fade so the form scrolls underneath it.
  Widget _sticky(Widget button) => Container(
    padding: const EdgeInsets.fromLTRB(24, 14, 24, 16),
    decoration: BoxDecoration(
      gradient: LinearGradient(
        begin: Alignment.topCenter,
        end: Alignment.bottomCenter,
        colors: [AppColors.background.withValues(alpha: 0), AppColors.background, AppColors.background],
        stops: const [0, 0.35, 1],
      ),
    ),
    child: button,
  );

  @override
  Widget build(BuildContext context) {
    final provider = context.watch<OnboardingProvider>();

    return Scaffold(
      body: SafeArea(
        child: Column(
          children: [
            Expanded(
              child: ListView(
                padding: const EdgeInsets.symmetric(horizontal: 24),
                children: cascade([
                  const SizedBox(height: 12),
                  const SignupBand(step: 3, total: 3, lead: 'A little about\n', accent: 'your story.'),
                  const SizedBox(height: 14),
                  const StepProgressBar(currentStep: 3, totalSteps: 3),
                  const SizedBox(height: 18),
                  Text('This helps us match you with the right care. You can skip anything.', style: AppTextStyles.body()),
                  const SizedBox(height: 24),
                  Text('SPOKEN WITH A THERAPIST BEFORE?', style: AppTextStyles.label()),
                  const SizedBox(height: 10),
                  Container(
                    padding: const EdgeInsets.all(6),
                    decoration: BoxDecoration(color: AppColors.progressTrack.withOpacity(0.5), borderRadius: BorderRadius.circular(18)),
                    child: Builder(
                      builder: (context) {
                        const options = ['Never', 'Yes, once or twice', 'In therapy now'];
                        final at = options.indexWhere((o) => o == provider.data.therapistHistory);
                        return Stack(
                          children: [
                            if (at >= 0)
                              Positioned.fill(
                                child: AnimatedAlign(
                                  alignment: Alignment(-1 + at * 1.0, 0),
                                  duration: const Duration(milliseconds: 360),
                                  curve: Motion.easeOut,
                                  child: FractionallySizedBox(
                                    widthFactor: 1 / 3,
                                    child: Container(
                                      margin: const EdgeInsets.symmetric(horizontal: 3),
                                      decoration: BoxDecoration(
                                        color: Colors.white,
                                        borderRadius: BorderRadius.circular(14),
                                        boxShadow: [BoxShadow(color: Colors.black.withValues(alpha: 0.06), blurRadius: 8, offset: const Offset(0, 2))],
                                      ),
                                    ),
                                  ),
                                ),
                              ),
                            Row(
                              children: options.map((option) {
                                final selected = provider.data.therapistHistory == option;
                                return Expanded(
                                  child: GestureDetector(
                                    behavior: HitTestBehavior.opaque,
                                    onTap: () => context.read<OnboardingProvider>().setTherapistHistory(option),
                                    child: Padding(
                                      padding: const EdgeInsets.symmetric(vertical: 14, horizontal: 3),
                                      child: AnimatedDefaultTextStyle(
                                        duration: const Duration(milliseconds: 220),
                                        textAlign: TextAlign.center,
                                        style: TextStyle(fontSize: 13, fontWeight: selected ? FontWeight.w700 : FontWeight.w500, color: AppColors.textDark),
                                        child: Text(option, textAlign: TextAlign.center),
                                      ),
                                    ),
                                  ),
                                );
                              }).toList(),
                            ),
                          ],
                        );
                      },
                    ),
                  ),
                  const SizedBox(height: 22),
                  _question('HAVE YOU BEEN DIAGNOSED BEFORE?', provider.data.diagnosis, provider.setDiagnosis),
                  _question('ARE YOU TAKING MEDICATION FOR IT?', provider.data.medication, provider.setMedication),
                  Text("WHAT'S BEEN ON YOUR MIND?", style: AppTextStyles.label()),
                  const SizedBox(height: 12),
                  if (_topicsError != null)
                    Row(
                      children: [
                        Expanded(child: Text(_topicsError!, style: AppTextStyles.body(size: 13))),
                        TextButton(onPressed: _loadTopics, child: const Text('Try again', style: TextStyle(color: AppColors.textDark, fontWeight: FontWeight.w700))),
                      ],
                    )
                  else if (_topics == null)
                    Shimmer(
                      child: Wrap(
                        spacing: 10,
                        runSpacing: 10,
                        children: [for (final w in const [96.0, 124.0, 88.0, 150.0, 110.0, 84.0]) SkeletonBox(width: w, height: 42, radius: 21)],
                      ),
                    )
                  else
                    Wrap(
                      spacing: 10,
                      runSpacing: 10,
                      children: [
                        for (final (i, topic) in _topics!.indexed)
                          SelectableChip(
                            index: i,
                            label: topic.name,
                            selected: provider.data.concerns.contains(topic.code),
                            onTap: () => provider.toggleConcern(topic.code),
                          ),
                      ],
                    ),
                  const SizedBox(height: 22),
                  Text('ANYTHING ELSE? (OPTIONAL)', style: AppTextStyles.label()),
                  const SizedBox(height: 10),
                  TextField(
                    controller: _notes,
                    minLines: 3,
                    maxLines: 8,
                    maxLength: 1000,
                    textCapitalization: TextCapitalization.sentences,
                    onChanged: provider.setHistoryNotes,
                    decoration: profileInputDecoration('A few words your psychologist should know', error: _notes.text.trim().isEmpty ? null : _notesError),
                  ),
                  const SizedBox(height: 22),
                  Container(
                    padding: const EdgeInsets.all(16),
                    decoration: BoxDecoration(color: AppColors.infoBoxBackground, borderRadius: BorderRadius.circular(16)),
                    child: Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Icon(Icons.shield_outlined, size: 18, color: AppColors.infoBoxText),
                        const SizedBox(width: 10),
                        Expanded(
                          child: RichText(
                            text: const TextSpan(
                              style: TextStyle(color: AppColors.infoBoxText, fontSize: 13, height: 1.4),
                              children: [
                                TextSpan(
                                  text: 'Optional and encrypted. ',
                                  style: TextStyle(fontWeight: FontWeight.w700),
                                ),
                                TextSpan(text: 'Only you and your current psychologist can read this. It is only asked here, and you can delete it later in Me → Privacy & data.'),
                              ],
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 12),
                ]),
              ),
            ),
            _sticky(
              Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  if (_saveError != null) ...[
                    Text("Your answers weren't saved. $_saveError", textAlign: TextAlign.center, style: const TextStyle(color: AppColors.sos, fontSize: 13, fontWeight: FontWeight.w600)),
                    const SizedBox(height: 10),
                  ],
                  PrimaryButton(label: _saveError == null ? 'Finish setup' : 'Try again', icon: null, loading: _submitting, onPressed: _notesError == null ? _finishSetup : null),
                  if (_saveError != null && !_submitting)
                    TextButton(onPressed: _goHome, child: const Text('Continue without saving', style: TextStyle(color: AppColors.textDark, fontWeight: FontWeight.w600))),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
