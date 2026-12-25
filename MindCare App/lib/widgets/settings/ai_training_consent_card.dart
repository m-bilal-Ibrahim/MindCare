import 'package:flutter/material.dart';

import '../../core/services/ai_consent_api.dart';
import '../../core/services/api_client.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../common/skeleton.dart';

/// "Help improve the AI" privacy switch. It only ever shows what the backend
/// has saved, so it stays where it was when a save fails.
class AiTrainingConsentCard extends StatefulWidget {
  const AiTrainingConsentCard({super.key, this.api});
  final AiConsentApi? api;

  @override
  State<AiTrainingConsentCard> createState() => _AiTrainingConsentCardState();
}

class _AiTrainingConsentCardState extends State<AiTrainingConsentCard> {
  late final AiConsentApi _api = widget.api ?? AiConsentApi();
  AiTrainingConsent? _consent;
  ApiException? _error;
  bool _saving = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final consent = await _api.get();
      if (mounted) setState(() => _consent = consent);
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e);
    }
  }

  void _retry() {
    setState(() => _error = null);
    _load();
  }

  Future<void> _toggle(bool on) async {
    setState(() => _saving = true);
    String message;
    try {
      _consent = await _api.set(on);
      message = _consent!.consented ? 'Thank you. You can turn this off any time.' : 'Turned off. Your care stays the same.';
    } on ApiException catch (e) {
      message = e.message;
    }
    if (!mounted) return;
    setState(() => _saving = false);
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(message)));
  }

  @override
  Widget build(BuildContext context) {
    final consent = _consent;
    final error = _error;
    if (consent == null && error == null) {
      return const Shimmer(child: SkeletonBox(height: 170, radius: 20));
    }
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(20)),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (consent == null) ...[
            const Text('Help improve the AI', style: _titleStyle),
            const SizedBox(height: 6),
            Text(error!.message, style: AppTextStyles.body(size: 13)),
            TextButton(
              onPressed: error.isSessionExpired
                  ? () => Navigator.of(context).pushNamedAndRemoveUntil('/welcome', (_) => false)
                  : _retry,
              child: Text(error.isSessionExpired ? 'Sign in' : 'Try again', style: const TextStyle(color: AppColors.textDark)),
            ),
          ] else ...[
            MergeSemantics(
              child: Row(
                children: [
                  const Expanded(child: Text('Help improve the AI', style: _titleStyle)),
                  Switch(
                    value: consent.consented,
                    activeThumbColor: AppColors.primaryDark,
                    onChanged: _saving ? null : _toggle,
                  ),
                ],
              ),
            ),
            const SizedBox(height: 4),
            Text(consent.wording, style: AppTextStyles.body(size: 13)),
            const SizedBox(height: 12),
            const Text(
              'Your care is the same whether this is on or off. You can turn it off any time.',
              style: TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: AppColors.textDark, height: 1.4),
            ),
          ],
        ],
      ),
    );
  }

  static const _titleStyle = TextStyle(fontWeight: FontWeight.w600, color: AppColors.textDark, fontSize: 14);
}
