import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/services/chat_api.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../common/primary_button.dart';

const _sosInk = Color(0xFFB0503C);
const _sosBg = Color(0xFFF7DCD6);

/// The chat notice, shown before the first message and again whenever the
/// backend says it changed. The text is the backend's, as it is.
class ChatNoticeCard extends StatelessWidget {
  const ChatNoticeCard({super.key, required this.notice, required this.accepting, required this.onAccept});
  final ChatNotice notice;
  final bool accepting;
  final VoidCallback onAccept;

  @override
  Widget build(BuildContext context) {
    return Container(
      margin: const EdgeInsets.only(top: 16),
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(color: AppColors.cardBackground, borderRadius: BorderRadius.circular(22)),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Icon(Icons.info_outline, color: AppColors.infoBoxText),
          const SizedBox(height: 10),
          Text('Before you chat with Aida', style: AppTextStyles.heading(size: 20)),
          const SizedBox(height: 10),
          Text(notice.text, style: AppTextStyles.body(size: 14, color: AppColors.textDark)),
          const SizedBox(height: 18),
          PrimaryButton(label: 'I understand', icon: null, loading: accepting, onPressed: accepting ? null : onAccept),
        ],
      ),
    );
  }
}

/// Buttons under an Aida reply. Wellness links carry the library's note.
class ChatActionButtons extends StatelessWidget {
  const ChatActionButtons({super.key, required this.actions, required this.onAction});
  final List<ChatAction> actions;

  /// [itemId] is set when a single library item was tapped.
  final void Function(ChatAction action, int? itemId) onAction;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 14),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          for (final a in actions) ...[
            if (a.type == ChatActionType.wellness && a.items.isNotEmpty) ...[
              Text(
                a.label,
                style: const TextStyle(fontWeight: FontWeight.w600, color: AppColors.textDark, fontSize: 13),
              ),
              const SizedBox(height: 6),
              Wrap(spacing: 8, runSpacing: 8, children: [for (final i in a.items) _pill(i.title, Icons.spa_outlined, () => onAction(a, i.id))]),
            ] else
              _pill(a.label, _icon(a.type), () => onAction(a, null)),
            if (a.type == ChatActionType.wellness && (a.note ?? '').isNotEmpty) ...[
              const SizedBox(height: 6),
              Text(a.note!, style: AppTextStyles.body(size: 11)),
            ],
            const SizedBox(height: 10),
          ],
        ],
      ),
    );
  }

  static IconData _icon(ChatActionType t) => switch (t) {
    ChatActionType.wellness => Icons.spa_outlined,
    ChatActionType.messagePsychologist => Icons.mail_outline,
    ChatActionType.findPsychologist => Icons.search,
    ChatActionType.checkIn => Icons.mood,
    ChatActionType.journal => Icons.menu_book_outlined,
    ChatActionType.sos => Icons.sos,
  };

  Widget _pill(String label, IconData icon, VoidCallback onTap) => OutlinedButton.icon(
    onPressed: onTap,
    icon: Icon(icon, size: 16, color: AppColors.textDark),
    label: Text(label, style: const TextStyle(color: AppColors.textDark, fontSize: 13)),
    style: OutlinedButton.styleFrom(
      backgroundColor: Colors.white,
      side: const BorderSide(color: AppColors.border),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
    ),
  );
}

/// safety: "concern" — a soft nudge towards the psychologist, plus SOS.
class ChatConcernCard extends StatelessWidget {
  const ChatConcernCard({super.key, required this.onSos});
  final VoidCallback onSos;

  @override
  Widget build(BuildContext context) {
    return Container(
      margin: const EdgeInsets.only(bottom: 14),
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(color: AppColors.infoBoxBackground, borderRadius: BorderRadius.circular(18)),
      child: Row(
        children: [
          const Icon(Icons.favorite_border, color: AppColors.infoBoxText, size: 20),
          const SizedBox(width: 12),
          const Expanded(
            child: Text('It might help to talk to your psychologist.', style: TextStyle(color: AppColors.infoBoxText, fontSize: 13, height: 1.4)),
          ),
          TextButton(
            onPressed: onSos,
            child: const Text(
              'SOS',
              style: TextStyle(color: AppColors.sos, fontWeight: FontWeight.w700),
            ),
          ),
        ],
      ),
    );
  }
}

/// safety: "crisis" — the SOS screen inside the chat. SOS is sent only when
/// the patient presses the button.
class ChatEmergencyCard extends StatelessWidget {
  const ChatEmergencyCard({super.key, required this.resources, required this.onPressSos, required this.sending, this.result});
  final EmergencyResources resources;
  final VoidCallback onPressSos;
  final bool sending;
  final SosResult? result;

  Future<void> _call(BuildContext context, String number) async {
    final ok = await launchUrl(Uri(scheme: 'tel', path: number.replaceAll(RegExp(r'[^\d+]'), '')));
    if (!ok && context.mounted) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text("Couldn't open the dialer. Call $number directly.")));
    }
  }

  @override
  Widget build(BuildContext context) {
    final r = result;
    final shown = r?.resources ?? resources;
    return Container(
      margin: const EdgeInsets.only(bottom: 14),
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(color: _sosBg, borderRadius: BorderRadius.circular(22)),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          const Text(
            "We're with you, right now.",
            style: TextStyle(color: _sosInk, fontSize: 22, fontFamily: 'serif'),
          ),
          const SizedBox(height: 8),
          Text(
            shown.message,
            style: const TextStyle(color: _sosInk, fontSize: 14, height: 1.4, fontWeight: FontWeight.w600),
          ),
          const SizedBox(height: 16),
          if (r == null)
            Semantics(
              button: true,
              label: 'Press SOS',
              child: ElevatedButton(
                onPressed: sending ? null : onPressSos,
                style: ElevatedButton.styleFrom(
                  backgroundColor: AppColors.sos,
                  disabledBackgroundColor: AppColors.sos.withValues(alpha: 0.6),
                  padding: const EdgeInsets.symmetric(vertical: 20),
                  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(18)),
                ),
                child: sending
                    ? const SizedBox(width: 22, height: 22, child: CircularProgressIndicator(strokeWidth: 2.4, color: Colors.white))
                    : const Text(
                        'Press SOS',
                        style: TextStyle(color: Colors.white, fontSize: 20, fontWeight: FontWeight.w700),
                      ),
              ),
            )
          else
            Container(
              padding: const EdgeInsets.all(14),
              decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(16)),
              child: Text(_sentText(r), style: const TextStyle(color: _sosInk, fontSize: 14, height: 1.4)),
            ),
          if (shown.psychologistName != null) ...[
            const SizedBox(height: 12),
            Text('Your psychologist: ${shown.psychologistName}', style: const TextStyle(color: _sosInk, fontSize: 13)),
          ],
          for (final (title, list) in [('HELPLINES', shown.helplines), ('HOSPITALS', shown.hospitals), ('ORGANISATIONS', shown.ngos)])
            if (list.isNotEmpty) ...[
              const SizedBox(height: 14),
              Text(
                title,
                style: const TextStyle(letterSpacing: 1, color: _sosInk, fontWeight: FontWeight.w700, fontSize: 11),
              ),
              for (final c in list)
                Padding(
                  padding: const EdgeInsets.only(top: 8),
                  child: Material(
                    color: Colors.white,
                    borderRadius: BorderRadius.circular(14),
                    clipBehavior: Clip.antiAlias,
                    child: ListTile(
                      dense: true,
                      title: Text(
                        c.name,
                        style: const TextStyle(fontWeight: FontWeight.w600, color: AppColors.textDark),
                      ),
                      subtitle: Text([c.number, c.detail].where((s) => s.isNotEmpty).join(' · ')),
                      trailing: c.number.isEmpty ? null : const Icon(Icons.call, color: AppColors.sos),
                      onTap: c.number.isEmpty ? null : () => _call(context, c.number),
                    ),
                  ),
                ),
            ],
        ],
      ),
    );
  }

  static String _sentText(SosResult r) {
    if (!r.recorded) return "We couldn't record your SOS. Please call one of the numbers below now.";
    final who = [if (r.contactsNotified > 0) 'your emergency contacts', if (r.psychologistNotified) 'your psychologist'];
    return who.isEmpty ? 'SOS sent. MindCare has been alerted.' : 'SOS sent. We let ${who.join(' and ')} know.';
  }
}
