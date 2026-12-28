import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../widgets/motion/motion.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/app_feedback.dart';
import '../../providers/therapy_provider.dart';
import '../../widgets/common/primary_button.dart';

class CancelSessionScreen extends StatefulWidget {
  const CancelSessionScreen({super.key, required this.session});
  final Map<String, dynamic> session;

  @override
  State<CancelSessionScreen> createState() => _CancelSessionScreenState();
}

class _CancelSessionScreenState extends State<CancelSessionScreen> {
  bool _saving = false;
  final _note = TextEditingController();

  @override
  void dispose() {
    _note.dispose();
    super.dispose();
  }

  Future<void> _cancel() async {
    final note = _note.text.trim();
    if (note.length == 1 || note.length > 500) return showMessage(context, 'Note must be between 2 and 500 characters.');
    setState(() => _saving = true);
    final navigator = Navigator.of(context);
    final therapy = context.read<TherapyProvider>();
    final ok = await runAction(context, () => therapy.cancelSession(widget.session['id'] as int, note: note), success: 'Session cancelled. Your therapist has been notified.');
    if (!mounted) return;
    if (ok) {
      navigator.pop();
    } else {
      setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final free = DateTime.tryParse(widget.session['free_cancellation_until'] as String? ?? '');
    final late = free != null && DateTime.now().isAfter(free);

    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 24),
          child: Column(
            children: [
              Row(
                children: [
                  IconButton(
                    onPressed: () => Navigator.of(context).maybePop(),
                    icon: const Icon(Icons.close, color: AppColors.textDark),
                  ),
                  const Expanded(
                    child: Text(
                      'CANCEL SESSION',
                      textAlign: TextAlign.center,
                      style: TextStyle(letterSpacing: 1, color: AppColors.textLabel, fontWeight: FontWeight.w600, fontSize: 12),
                    ),
                  ),
                  const SizedBox(width: 48),
                ],
              ),
              Expanded(
                child: ListView(
                  children: cascade([
                    const SizedBox(height: 8),
                    Text('Cancel ${sessionTimeLabel(widget.session['starts_at'] as String)}?', style: AppTextStyles.heading(size: 24)),
                    const SizedBox(height: 8),
                    Text(late ? 'It is close to the start, so this will count as a late cancellation.' : 'The time is released for someone else.', style: AppTextStyles.body()),
                    const SizedBox(height: 12),
                    Container(
                      padding: const EdgeInsets.all(14),
                      decoration: BoxDecoration(color: AppColors.insightBoltBg, borderRadius: BorderRadius.circular(16)),
                      child: Text(
                        "If you've paid and cancel late, the payment isn't refunded. Otherwise you get it all back.",
                        style: AppTextStyles.body(size: 13, color: AppColors.textDark),
                      ),
                    ),
                    const SizedBox(height: 20),
                    Container(
                      decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(18)),
                      child: TextField(
                        controller: _note,
                        maxLines: 4,
                        maxLength: 500,
                        decoration: const InputDecoration(
                          border: InputBorder.none,
                          contentPadding: EdgeInsets.all(16),
                          hintText: 'A note to your therapist (optional)',
                        ),
                      ),
                    ),
                  ]),
                ),
              ),
              Padding(
                padding: const EdgeInsets.only(bottom: 20),
                child: Row(
                  children: [
                    Expanded(
                      child: OutlinedButton(
                        onPressed: () => Navigator.of(context).maybePop(),
                        style: OutlinedButton.styleFrom(
                          padding: const EdgeInsets.symmetric(vertical: 16),
                          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
                          side: const BorderSide(color: AppColors.border),
                        ),
                        child: const Text('Keep session', style: TextStyle(color: AppColors.textDark, fontWeight: FontWeight.w600)),
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(child: PrimaryButton(label: 'Cancel session', icon: null, loading: _saving, onPressed: _cancel)),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
