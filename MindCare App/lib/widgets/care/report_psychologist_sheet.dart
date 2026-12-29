import 'package:flutter/material.dart';

import '../../core/services/api_client.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/app_feedback.dart';
import '../../core/utils/validators.dart';
import '../common/primary_button.dart';

/// Reports a psychologist the patient is or was in care with. Admins review it
/// (POST /moderation/reports/).
Future<void> showReportPsychologist(BuildContext context, {required int psychologistId, ApiClient? api}) async {
  final sent = await showModalBottomSheet<bool>(
    context: context,
    isScrollControlled: true,
    backgroundColor: AppColors.background,
    shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(24))),
    builder: (_) => _ReportSheet(psychologistId: psychologistId, api: api ?? ApiClient.instance),
  );
  if (sent == true && context.mounted) showMessage(context, 'Report sent. Our team will review it.');
}

class _ReportSheet extends StatefulWidget {
  const _ReportSheet({required this.psychologistId, required this.api});
  final int psychologistId;
  final ApiClient api;

  @override
  State<_ReportSheet> createState() => _ReportSheetState();
}

class _ReportSheetState extends State<_ReportSheet> {
  static const _reasons = {
    'harassment': 'Harassment or bullying',
    'threats_or_violence': 'Threats or violence',
    'inappropriate_content': 'Inappropriate messages or content',
    'unprofessional_conduct': 'Unprofessional conduct',
    'privacy_breach': 'Shared my private information',
    'other': 'Something else',
  };

  final _description = TextEditingController();
  String? _reason;
  bool _sending = false;
  String? _error;

  String? get _descriptionError => Validators.freeText(_description.text, label: 'Description', min: 10, max: 1000);

  @override
  void dispose() {
    _description.dispose();
    super.dispose();
  }

  Future<void> _send() async {
    if (_reason == null) return setState(() => _error = 'Choose a reason.');
    if (_descriptionError != null) return;
    setState(() {
      _sending = true;
      _error = null;
    });
    final description = Validators.normalizeMultiline(_description.text);
    try {
      await widget.api.post('/moderation/reports/', {
        'psychologist': widget.psychologistId,
        'reason': _reason,
        if (description.isNotEmpty) 'description': description,
      });
      if (mounted) Navigator.pop(context, true);
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _sending = false;
        _error = e.message;
      });
    }
  }

  @override
  Widget build(BuildContext context) => Padding(
        padding: EdgeInsets.only(bottom: MediaQuery.of(context).viewInsets.bottom),
        child: SafeArea(
          child: SingleChildScrollView(
            padding: const EdgeInsets.fromLTRB(24, 20, 24, 16),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text("What's wrong?", style: AppTextStyles.heading(size: 24)),
                const SizedBox(height: 6),
                Text('Only MindCare admins read this. In danger now? Use SOS instead.', style: AppTextStyles.body(size: 13)),
                const SizedBox(height: 14),
                for (final r in _reasons.entries)
                  ListTile(
                    contentPadding: EdgeInsets.zero,
                    dense: true,
                    selected: _reason == r.key,
                    onTap: () => setState(() => _reason = r.key),
                    leading: Icon(_reason == r.key ? Icons.radio_button_checked : Icons.radio_button_off, color: _reason == r.key ? AppColors.progressActive : AppColors.textMuted),
                    title: Text(r.value, style: AppTextStyles.body(size: 14, color: AppColors.textDark)),
                  ),
                const SizedBox(height: 8),
                TextField(
                  controller: _description,
                  minLines: 2,
                  maxLines: 4,
                  maxLength: 1000,
                  onChanged: (_) => setState(() {}),
                  decoration: InputDecoration(
                    hintText: 'What happened? (optional)',
                    errorText: _description.text.trim().isEmpty ? null : _descriptionError,
                    errorMaxLines: 2,
                  ),
                ),
                if (_error != null) Text(_error!, style: const TextStyle(color: AppColors.sos, fontSize: 13)),
                const SizedBox(height: 12),
                PrimaryButton(label: 'Send report', icon: null, loading: _sending, onPressed: _send),
              ],
            ),
          ),
        ),
      );
}
