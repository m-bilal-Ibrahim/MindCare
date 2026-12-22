import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/services/api_client.dart';
import '../../core/services/community_api.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/validators.dart';
import '../../models/community_data.dart';

/// What happened in the menu, so the screen can update its list.
enum ContentAction { hidden, blocked, removedMember, deleted, reported }

/// Menu for a post or comment: report, hide (posts), block the author,
/// remove the member (circle creator) and delete (own, or creator).
Future<ContentAction?> showContentOptions(
  BuildContext context, {
  required CommunityApi api,
  required ReportTarget target,
  required int id,
  required Author author,
  required bool viewerIsCreator,
}) async {
  final isPost = target == ReportTarget.post;
  final path = isPost ? 'posts' : 'comments';
  final noun = isPost ? 'post' : 'comment';
  final messenger = ScaffoldMessenger.of(context);

  final choice = await showModalBottomSheet<String>(
    context: context,
    backgroundColor: Colors.transparent,
    builder: (sheet) => _Sheet(
      children: [
        if (!author.isMine) _SheetOption(icon: Icons.flag_outlined, label: 'Report $noun', onTap: () => Navigator.pop(sheet, 'report')),
        if (isPost && !author.isMine) _SheetOption(icon: Icons.visibility_off_outlined, label: 'Hide this post', onTap: () => Navigator.pop(sheet, 'hide')),
        if (!author.isMine) _SheetOption(icon: Icons.block, label: 'Block ${author.name}', onTap: () => Navigator.pop(sheet, 'block')),
        if (viewerIsCreator && !author.isMine)
          _SheetOption(icon: Icons.person_remove_outlined, label: 'Remove from circle', isDestructive: true, onTap: () => Navigator.pop(sheet, 'remove')),
        if (author.isMine || viewerIsCreator)
          _SheetOption(icon: Icons.delete_outline, label: 'Delete $noun', isDestructive: true, onTap: () => Navigator.pop(sheet, 'delete')),
        _SheetOption(icon: Icons.close, label: 'Cancel', onTap: () => Navigator.pop(sheet)),
      ],
    ),
  );
  if (choice == null || !context.mounted) return null;

  if (choice == 'report') {
    final done = await showReportSheet(context, api: api, target: target, id: id);
    return done ? ContentAction.reported : null;
  }

  final (String title, String body, String confirm)? ask = switch (choice) {
    'block' => ('Block ${author.name}?', "You won't see their posts or comments any more. You can unblock them from Blocked people.", 'Block'),
    'remove' => ('Remove ${author.name}?', "They'll leave this circle and can't join it again.", 'Remove'),
    'delete' => ('Delete this $noun?', "This can't be undone.", 'Delete'),
    _ => null,
  };
  if (ask != null) {
    final ok = await confirmDialog(context, title: ask.$1, body: ask.$2, confirm: ask.$3);
    if (!ok || !context.mounted) return null;
  }

  try {
    switch (choice) {
      case 'hide':
        await api.hidePost(id);
        messenger.showSnackBar(const SnackBar(content: Text("Hidden. You won't see this post again.")));
        return ContentAction.hidden;
      case 'block':
        await api.blockAuthor(path, id);
        messenger.showSnackBar(SnackBar(content: Text('${author.name} is blocked.')));
        return ContentAction.blocked;
      case 'remove':
        await api.removeAuthor(path, id);
        messenger.showSnackBar(SnackBar(content: Text('${author.name} was removed from the circle.')));
        return ContentAction.removedMember;
      case 'delete':
        isPost ? await api.deletePost(id) : await api.deleteComment(id);
        messenger.showSnackBar(SnackBar(content: Text('Your $noun was deleted.')));
        return ContentAction.deleted;
    }
  } on ApiException catch (e) {
    messenger.showSnackBar(SnackBar(content: Text(e.message)));
  }
  return null;
}

Future<bool> confirmDialog(BuildContext context, {required String title, required String body, required String confirm}) async {
  final ok = await showDialog<bool>(
    context: context,
    builder: (d) => AlertDialog(
      backgroundColor: AppColors.background,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
      title: Text(
        title,
        style: const TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark),
      ),
      content: Text(body, style: AppTextStyles.body(size: 14)),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(d, false),
          child: const Text('Cancel', style: TextStyle(color: AppColors.textMuted)),
        ),
        TextButton(
          onPressed: () => Navigator.pop(d, true),
          child: Text(
            confirm,
            style: const TextStyle(color: AppColors.sos, fontWeight: FontWeight.w700),
          ),
        ),
      ],
    ),
  );
  return ok == true;
}

/// Reason picker plus an optional description (10–1000). A self-harm report
/// shows the backend's notice and helplines. Returns true when sent.
Future<bool> showReportSheet(BuildContext context, {required CommunityApi api, required ReportTarget target, required int id}) async {
  final sent = await showModalBottomSheet<SafetyNotice?>(
    context: context,
    isScrollControlled: true,
    backgroundColor: AppColors.background,
    shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(24))),
    builder: (_) => _ReportForm(api: api, target: target, id: id),
  );
  if (sent == null || !context.mounted) return false;
  if (sent.notice.isNotEmpty) {
    await showSafetyNotice(context, sent);
  } else {
    ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Thanks for telling us. Our team will look at it.')));
  }
  return true;
}

class _ReportForm extends StatefulWidget {
  const _ReportForm({required this.api, required this.target, required this.id});
  final CommunityApi api;
  final ReportTarget target;
  final int id;

  @override
  State<_ReportForm> createState() => _ReportFormState();
}

class _ReportFormState extends State<_ReportForm> {
  final _description = TextEditingController();
  ReportReason? _reason;
  bool _sending = false;
  String? _error;

  String? get _descriptionError => Validators.freeText(_description.text, label: 'Description', min: 10, max: 1000);

  @override
  void dispose() {
    _description.dispose();
    super.dispose();
  }

  Future<void> _send() async {
    if (_reason == null || _descriptionError != null) return;
    setState(() {
      _sending = true;
      _error = null;
    });
    try {
      final safety = await widget.api.report(widget.target, widget.id, _reason!, description: Validators.normalizeMultiline(_description.text));
      if (mounted) Navigator.pop(context, safety ?? const SafetyNotice(notice: '', helplines: []));
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.fieldErrors['description'] ?? e.message);
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Padding(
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
              Text("The person won't know who reported it.", style: AppTextStyles.body(size: 13)),
              const SizedBox(height: 14),
              for (final r in ReportReason.values)
                RadioListTile<ReportReason>(
                  value: r,
                  groupValue: _reason,
                  onChanged: (v) => setState(() => _reason = v),
                  title: Text(r.label, style: AppTextStyles.body(size: 14, color: AppColors.textDark)),
                  dense: true,
                  contentPadding: EdgeInsets.zero,
                  activeColor: AppColors.chipSelected,
                ),
              const SizedBox(height: 8),
              TextField(
                controller: _description,
                minLines: 2,
                maxLines: 4,
                maxLength: 1000,
                onChanged: (_) => setState(() {}),
                decoration: InputDecoration(
                  hintText: 'Anything else we should know? (optional)',
                  errorText: _description.text.trim().isEmpty ? null : _descriptionError,
                  errorMaxLines: 2,
                  filled: true,
                  fillColor: Colors.white,
                  border: OutlineInputBorder(
                    borderRadius: BorderRadius.circular(14),
                    borderSide: const BorderSide(color: AppColors.border),
                  ),
                ),
              ),
              if (_error != null) Text(_error!, style: const TextStyle(color: AppColors.sos, fontSize: 12)),
              const SizedBox(height: 12),
              SizedBox(
                width: double.infinity,
                height: 52,
                child: ElevatedButton(
                  onPressed: _reason == null || _sending || _descriptionError != null ? null : _send,
                  style: ElevatedButton.styleFrom(
                    backgroundColor: AppColors.primaryDark,
                    elevation: 0,
                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
                  ),
                  child: _sending
                      ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(color: Colors.white, strokeWidth: 2.2))
                      : const Text(
                          'Send report',
                          style: TextStyle(color: Colors.white, fontWeight: FontWeight.w700),
                        ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// The self-harm notice with a call button per helpline.
Future<void> showSafetyNotice(BuildContext context, SafetyNotice safety) {
  return showModalBottomSheet(
    context: context,
    isScrollControlled: true,
    backgroundColor: AppColors.background,
    shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(24))),
    builder: (sheet) => SafeArea(
      child: SingleChildScrollView(
        padding: const EdgeInsets.fromLTRB(24, 20, 24, 16),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Icon(Icons.favorite_outline, color: AppColors.sos),
            const SizedBox(height: 10),
            Text(safety.notice, style: AppTextStyles.body(size: 15, color: AppColors.textDark)),
            const SizedBox(height: 16),
            for (final h in safety.helplines)
              Container(
                margin: const EdgeInsets.only(bottom: 10),
                padding: const EdgeInsets.fromLTRB(16, 12, 8, 12),
                decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(16)),
                child: Row(
                  children: [
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            h.name,
                            style: const TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark),
                          ),
                          Text(h.number, style: AppTextStyles.body(size: 13)),
                          if (h.description.isNotEmpty) Text(h.description, style: AppTextStyles.body(size: 12)),
                        ],
                      ),
                    ),
                    TextButton.icon(
                      onPressed: () => launchUrl(Uri(scheme: 'tel', path: h.number.replaceAll(RegExp(r'[^\d+]'), ''))),
                      icon: const Icon(Icons.call, size: 18, color: AppColors.sos),
                      label: const Text(
                        'Call',
                        style: TextStyle(color: AppColors.sos, fontWeight: FontWeight.w700),
                      ),
                    ),
                  ],
                ),
              ),
            const SizedBox(height: 6),
            SizedBox(
              width: double.infinity,
              child: TextButton(
                onPressed: () => Navigator.pop(sheet),
                child: const Text('Close', style: TextStyle(color: AppColors.textMuted)),
              ),
            ),
          ],
        ),
      ),
    ),
  );
}

class _Sheet extends StatelessWidget {
  const _Sheet({required this.children});
  final List<Widget> children;

  @override
  Widget build(BuildContext context) {
    return SafeArea(
      child: Container(
        margin: const EdgeInsets.all(16),
        padding: const EdgeInsets.symmetric(vertical: 8),
        decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(24)),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Container(
              margin: const EdgeInsets.symmetric(vertical: 10),
              width: 40,
              height: 4,
              decoration: BoxDecoration(color: AppColors.border, borderRadius: BorderRadius.circular(4)),
            ),
            ...children,
            const SizedBox(height: 6),
          ],
        ),
      ),
    );
  }
}

class _SheetOption extends StatelessWidget {
  const _SheetOption({required this.icon, required this.label, required this.onTap, this.isDestructive = false});
  final IconData icon;
  final String label;
  final VoidCallback onTap;
  final bool isDestructive;

  @override
  Widget build(BuildContext context) {
    final color = isDestructive ? AppColors.sos : AppColors.textDark;
    return InkWell(
      onTap: onTap,
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 14, horizontal: 20),
        child: Row(
          children: [
            Icon(icon, size: 20, color: color),
            const SizedBox(width: 16),
            Expanded(
              child: Text(
                label,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(fontSize: 15, fontWeight: FontWeight.w600, color: color),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
