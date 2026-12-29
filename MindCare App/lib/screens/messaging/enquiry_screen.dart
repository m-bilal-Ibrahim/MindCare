import 'dart:async';

import 'package:flutter/material.dart';

import '../../core/services/api_client.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/app_feedback.dart';
import '../../main.dart';
import '../../widgets/common/async_view.dart' show MessageView;
import '../../widgets/common/page_skeletons.dart';
import '../../widgets/messaging/message_composer.dart';
import '../circles/circle_detail_screen.dart' show SafetyNoticeBox;
import '../profile/personal_details_screen.dart';
import '../sos/sos_screen.dart';
import 'conversation_screen.dart' show MessageBubble;

/// The server's own notice, needed before the first message exists.
const _firstNotice = 'Enquiries are for questions about working together, not for emergencies or medical details. '
    'In an emergency, press the SOS button or call your local emergency number.';

/// Questions to a psychologist with a public profile, before any care.
/// Without an [id] the first message opens the enquiry.
class EnquiryScreen extends StatefulWidget {
  const EnquiryScreen({super.key, this.id, this.psychologistId, this.name = 'Enquiry', this.api}) : assert(id != null || psychologistId != null);
  final int? id;
  final int? psychologistId;
  final String name;
  final ApiClient? api;

  @override
  State<EnquiryScreen> createState() => _EnquiryScreenState();
}

class _EnquiryScreenState extends State<EnquiryScreen> {
  static const _base = '/messaging/enquiries/';

  late final ApiClient _api = widget.api ?? ApiClient.instance;
  late int? _id = widget.id;
  final _input = TextEditingController();
  Map<String, dynamic>? _enquiry;
  String? _error;
  bool _sending = false;
  bool _requesting = false;
  Timer? _poll;

  @override
  void initState() {
    super.initState();
    _load();
    // The server has no push: poll while the page is open.
    _poll = Timer.periodic(const Duration(seconds: 10), (_) => _load());
  }

  @override
  void dispose() {
    _poll?.cancel();
    _input.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    if (_id == null || _sending) return;
    try {
      final body = await _api.get('$_base$_id/') as Map<String, dynamic>;
      if (mounted && !_sending) {
        setState(() {
          _enquiry = body;
          _error = null;
        });
      }
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  Future<void> _send() async {
    final text = _input.text.trim();
    if (text.isEmpty || _sending) return;
    setState(() => _sending = true);
    await runAction(context, () async {
      final saved = await (_id == null
          ? _api.post(_base, {'psychologist': widget.psychologistId, 'body': text})
          : _api.post('$_base$_id/messages/', {'body': text})) as Map<String, dynamic>;
      _enquiry = saved;
      _id = saved['id'] as int;
      _input.clear();
    });
    if (mounted) setState(() => _sending = false);
  }

  Future<void> _requestCare() async {
    setState(() => _requesting = true);
    try {
      await _api.post('$_base$_id/care-request/', const {});
      if (mounted) showMessage(context, "Request sent. You'll get a notification when they answer.");
    } on ApiException catch (e) {
      if (!mounted) return;
      showMessage(context, e.fieldErrors.values.firstOrNull ?? e.message);
      // The backend asks for a date of birth before the first request.
      if (e.fieldErrors.containsKey('date_of_birth')) _open(const PersonalDetailsScreen());
    }
    if (mounted) setState(() => _requesting = false);
  }

  void _open(Widget screen) => Navigator.of(context).push(MaterialPageRoute(builder: (_) => MobileFrame(child: screen)));

  @override
  Widget build(BuildContext context) {
    final e = _enquiry;
    final messages = (e?['messages'] as List? ?? const []).whereType<Map<String, dynamic>>().toList().reversed.toList();
    final canSend = _id == null || e?['can_send'] == true;
    final name = (e?['other_party'] as Map<String, dynamic>?)?['name'] as String? ?? widget.name;
    return Scaffold(
      backgroundColor: AppColors.background,
      appBar: AppBar(
        backgroundColor: Colors.white,
        surfaceTintColor: Colors.white,
        titleSpacing: 0,
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(name, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700, color: AppColors.textDark)),
            Text('Enquiry · they see a nickname, not your name', style: AppTextStyles.body(size: 12)),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => _open(const SosScreen()),
            child: const Text('SOS', style: TextStyle(color: AppColors.sos, fontWeight: FontWeight.w700)),
          ),
        ],
      ),
      body: SafeArea(
        child: _id != null && e == null
            ? (_error == null ? const ConversationSkeleton() : Center(child: MessageView(text: _error!, icon: Icons.cloud_off_outlined, actionLabel: 'Try again', onAction: _load)))
            : Column(
                children: [
                  Padding(padding: const EdgeInsets.fromLTRB(16, 12, 16, 0), child: SafetyNoticeBox(text: '${e?['safety_notice'] ?? _firstNotice}')),
                  Expanded(
                    child: messages.isEmpty
                        ? const Center(child: MessageView(text: 'Ask about their approach, times or fees.', icon: Icons.chat_bubble_outline))
                        : ListView(
                            reverse: true,
                            padding: const EdgeInsets.all(16),
                            children: [for (final m in messages) MessageBubble(message: m, at: DateTime.parse(m['created_at'] as String).toLocal())],
                          ),
                  ),
                  if (e?['status'] == 'open')
                    TextButton(
                      onPressed: _requesting ? null : _requestCare,
                      child: Text(_requesting ? 'Sending…' : 'Request care', style: const TextStyle(color: AppColors.textDark, fontWeight: FontWeight.w700)),
                    ),
                  if (canSend)
                    MessageComposer(controller: _input, sending: _sending, onSend: _send, maxLength: 1000)
                  else
                    Container(
                      width: double.infinity,
                      margin: const EdgeInsets.fromLTRB(16, 4, 16, 12),
                      padding: const EdgeInsets.all(14),
                      decoration: BoxDecoration(color: AppColors.infoBoxBackground, borderRadius: BorderRadius.circular(16)),
                      child: Text(
                        e?['status'] == 'open' ? 'You can write again once they reply.' : 'This psychologist declined the enquiry. You can still read it.',
                        textAlign: TextAlign.center,
                        style: const TextStyle(fontSize: 13, color: AppColors.infoBoxText),
                      ),
                    ),
                ],
              ),
      ),
    );
  }
}
