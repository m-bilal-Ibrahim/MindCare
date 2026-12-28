import 'dart:async';

import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../widgets/motion/motion.dart';
import '../../core/services/api_client.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/app_feedback.dart';
import '../../core/utils/date_labels.dart';
import '../../main.dart';
import '../../widgets/common/async_view.dart';
import '../../widgets/common/load_more.dart';
import '../../widgets/common/page_skeletons.dart';
import '../../widgets/messaging/chat_avatar.dart';
import '../care/therapist_detail_screen.dart';
import '../sos/sos_screen.dart';

/// One conversation. Polled every 10 s while open (no push).
class ConversationScreen extends StatefulWidget {
  const ConversationScreen({super.key, required this.id, this.api});
  final int id;
  final ApiClient? api;

  @override
  State<ConversationScreen> createState() => _ConversationScreenState();
}

class _ConversationScreenState extends State<ConversationScreen> {
  late final ApiClient _api = widget.api ?? ApiClient.instance;
  final _input = TextEditingController();
  Map<String, dynamic>? _conversation;
  List<Map<String, dynamic>> _messages = const [];
  String? _error;
  bool _sending = false;
  Timer? _poll;

  String get _base => '/messaging/conversations/${widget.id}';

  @override
  void initState() {
    super.initState();
    _load();
    _poll = Timer.periodic(const Duration(seconds: 10), (_) => _load());
  }

  @override
  void dispose() {
    _poll?.cancel();
    _input.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    try {
      final conversation = _conversation ?? await _api.get('$_base/') as Map<String, dynamic>;
      final page = await _api.get('$_base/messages/', query: {'limit': '50'}) as Map<String, dynamic>;
      final messages = rowsOf(page);
      if (_messages.isEmpty) _olderCursor = page['next_before'];
      if (messages.any((m) => m['is_mine'] != true && m['read_at'] == null)) await _api.post('$_base/read/', const {});
      if (!mounted) return;
      setState(() {
        _conversation = conversation;
        // Keeps the older pages the patient has scrolled back to.
        final oldest = messages.isEmpty ? null : messages.last['id'] as int;
        _messages = [...messages, if (oldest != null) ..._messages.where((m) => (m['id'] as int) < oldest)];
        _error = null;
      });
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  Object? _olderCursor;
  bool _loadingOlder = false;

  Future<void> _loadOlder() async {
    if (_olderCursor == null || _loadingOlder) return;
    _loadingOlder = true;
    try {
      final page = await _api.get('$_base/messages/', query: {'limit': '50', 'before': '$_olderCursor'}) as Map<String, dynamic>;
      if (!mounted) return;
      setState(() {
        _messages = [..._messages, ...rowsOf(page)];
        _olderCursor = page['next_before'];
      });
    } on ApiException catch (_) {
      // Scrolling again retries.
    } finally {
      _loadingOlder = false;
    }
  }

  Future<void> _send() async {
    final body = _input.text.trim();
    if (body.isEmpty || _sending) return;
    setState(() => _sending = true);
    if (await runAction(context, () => _api.post('$_base/messages/', {'body': body}))) _input.clear();
    if (mounted) setState(() => _sending = false);
    await _load();
  }

  /// Enter sends; Shift+Enter starts a new line.
  KeyEventResult _onKey(FocusNode _, KeyEvent event) {
    final enter = event.logicalKey == LogicalKeyboardKey.enter || event.logicalKey == LogicalKeyboardKey.numpadEnter;
    if (!enter || event is KeyUpEvent) return KeyEventResult.ignored;
    if (!HardwareKeyboard.instance.isShiftPressed) {
      if (event is KeyDownEvent) _send();
      return KeyEventResult.handled;
    }
    final v = _input.value;
    final at = v.selection.isValid ? v.selection : TextSelection.collapsed(offset: v.text.length);
    _input.value = TextEditingValue(
      text: v.text.replaceRange(at.start, at.end, '\n'),
      selection: TextSelection.collapsed(offset: at.start + 1),
    );
    return KeyEventResult.handled;
  }

  Future<void> _delete(Map<String, dynamic> m) async {
    if (m['can_delete'] != true) return;
    if (await runAction(context, () => _api.delete('$_base/messages/${m['id']}/'), success: 'Message deleted.')) {
      m['is_deleted'] = true; // older pages aren't fetched again
      await _load();
    }
  }

  void _open(Widget screen) => Navigator.of(context).push(MaterialPageRoute(builder: (_) => MobileFrame(child: screen)));

  @override
  Widget build(BuildContext context) {
    final c = _conversation;
    final other = c?['other_party'] as Map<String, dynamic>?;
    return Scaffold(
      backgroundColor: AppColors.background,
      appBar: AppBar(
        backgroundColor: Colors.white,
        surfaceTintColor: Colors.white,
        titleSpacing: 0,
        title: other == null
            ? const Text('Messages')
            // The name opens the psychologist's profile.
            : InkWell(
                borderRadius: BorderRadius.circular(14),
                onTap: () => _open(TherapistDetailScreen(psychologistId: other['id'] as int)),
                child: Padding(
                  padding: const EdgeInsets.symmetric(vertical: 6),
                  child: Row(
                    children: [
                      ChatAvatar(psychologistId: other['id'] as int, name: '${other['name']}'),
                      const SizedBox(width: 12),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              '${other['name']}',
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700, color: AppColors.textDark),
                            ),
                            Text(c!['can_send'] == true ? 'Your psychologist · view profile' : 'Past psychologist · view profile', style: AppTextStyles.body(size: 12)),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
              ),
      ),
      body: SafeArea(
        child: c == null
            ? (_error == null ? const ConversationSkeleton() : Center(child: MessageView(text: _error!, icon: Icons.cloud_off_outlined, actionLabel: 'Try again', onAction: _load)))
            : Column(
                children: [
                  if (_error != null)
                    Padding(padding: const EdgeInsets.fromLTRB(16, 8, 16, 0), child: Text(_error!, style: const TextStyle(color: AppColors.sos, fontSize: 12))),
                  Expanded(
                    child: _messages.isEmpty
                        ? const Center(child: MessageView(text: 'No messages yet.', icon: Icons.chat_bubble_outline))
                        : LoadMore(
                            onLoadMore: _loadOlder,
                            child: ListView.builder(
                              reverse: true, // newest first from the server
                              padding: const EdgeInsets.all(16),
                              itemCount: _messages.length,
                              itemBuilder: (context, i) {
                                final m = _messages[i];
                                final at = _timeOf(m);
                                final newDay = i == _messages.length - 1 || !DateUtils.isSameDay(at, _timeOf(_messages[i + 1]));
                                return Column(
                                  crossAxisAlignment: CrossAxisAlignment.stretch,
                                  children: [
                                    if (newDay) _DayChip(day: at),
                                    // The newest one slides in.
                                    if (i == 0)
                                      Reveal(key: ValueKey(m['id']), distance: 14, child: _Bubble(message: m, at: at, onLongPress: () => _delete(m)))
                                    else
                                      _Bubble(message: m, at: at, onLongPress: () => _delete(m)),
                                  ],
                                );
                              },
                            ),
                          ),
                  ),
                  Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 16),
                    child: Row(
                      children: [
                        Expanded(child: Text('${c['safety_notice'] ?? ''}', style: const TextStyle(fontSize: 11, color: AppColors.textMuted))),
                        TextButton(
                          onPressed: () => _open(const SosScreen()),
                          child: const Text('SOS', style: TextStyle(color: AppColors.sos, fontWeight: FontWeight.w700)),
                        ),
                      ],
                    ),
                  ),
                  if (c['can_send'] == true)
                    _composer()
                  else
                    Container(
                      width: double.infinity,
                      margin: const EdgeInsets.fromLTRB(16, 4, 16, 12),
                      padding: const EdgeInsets.all(14),
                      decoration: BoxDecoration(color: AppColors.infoBoxBackground, borderRadius: BorderRadius.circular(16)),
                      child: const Text(
                        'You can read this chat any time. New messages are off because care with this psychologist has ended.',
                        textAlign: TextAlign.center,
                        style: TextStyle(fontSize: 13, color: AppColors.infoBoxText),
                      ),
                    ),
                ],
              ),
      ),
    );
  }

  static DateTime _timeOf(Map<String, dynamic> m) => DateTime.parse(m['created_at'] as String).toLocal();

  Widget _composer() => Padding(
        padding: const EdgeInsets.fromLTRB(16, 4, 16, 12),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.end,
          children: [
            Expanded(
              child: Focus(
                canRequestFocus: false,
                skipTraversal: true,
                onKeyEvent: _onKey,
                child: TextField(
                controller: _input,
                // Phones: "text" shows the keyboard's own Send key. Browsers
                // need "multiline", or they drop the new line.
                keyboardType: kIsWeb ? TextInputType.multiline : TextInputType.text,
                textInputAction: TextInputAction.send,
                onEditingComplete: () {}, // keeps the keyboard open
                onSubmitted: (_) {
                  if (!HardwareKeyboard.instance.isShiftPressed) _send();
                },
                minLines: 1,
                maxLines: 4,
                maxLength: 2000,
                textCapitalization: TextCapitalization.sentences,
                // Only counts out loud once the limit is near.
                buildCounter: (_, {required currentLength, required isFocused, maxLength}) => currentLength < 1500 ? null : Text('$currentLength / $maxLength'),
                decoration: InputDecoration(
                  hintText: 'Write a message',
                  filled: true,
                  fillColor: Colors.white,
                  contentPadding: const EdgeInsets.symmetric(horizontal: 18, vertical: 13),
                  border: OutlineInputBorder(borderRadius: BorderRadius.circular(24), borderSide: BorderSide.none),
                ),
              ),
              ),
            ),
            const SizedBox(width: 8),
            ValueListenableBuilder(
              valueListenable: _input,
              builder: (_, value, __) => IconButton.filled(
                tooltip: 'Send',
                style: IconButton.styleFrom(backgroundColor: AppColors.primaryDark, foregroundColor: Colors.white, fixedSize: const Size(48, 48)),
                onPressed: _sending || value.text.trim().isEmpty ? null : _send,
                icon: const Icon(Icons.send_rounded, size: 20),
              ),
            ),
          ],
        ),
      );
}

class _DayChip extends StatelessWidget {
  const _DayChip({required this.day});
  final DateTime day;

  @override
  Widget build(BuildContext context) => Center(
        child: Container(
          margin: const EdgeInsets.only(top: 6, bottom: 12),
          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 5),
          decoration: BoxDecoration(color: AppColors.progressTrack, borderRadius: BorderRadius.circular(12)),
          child: Text(DateLabels.day(day), style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w600, color: AppColors.textDark)),
        ),
      );
}

/// Mine on the right with ticks (two once read), theirs on the left.
class _Bubble extends StatelessWidget {
  const _Bubble({required this.message, required this.at, required this.onLongPress});
  final Map<String, dynamic> message;
  final DateTime at;
  final VoidCallback onLongPress;

  @override
  Widget build(BuildContext context) {
    final mine = message['is_mine'] == true;
    final deleted = message['is_deleted'] == true;
    final read = message['read_at'] != null;
    const round = Radius.circular(18), tail = Radius.circular(4);
    return Align(
      alignment: mine ? Alignment.centerRight : Alignment.centerLeft,
      child: GestureDetector(
        onLongPress: onLongPress,
        child: Container(
          constraints: const BoxConstraints(maxWidth: 280),
          margin: const EdgeInsets.only(bottom: 6),
          padding: const EdgeInsets.fromLTRB(14, 10, 12, 7),
          decoration: BoxDecoration(
            color: mine ? const Color(0xFFFFDFA3) : Colors.white,
            borderRadius: BorderRadius.only(topLeft: round, topRight: round, bottomLeft: mine ? round : tail, bottomRight: mine ? tail : round),
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.end,
            children: [
              Text(
                deleted ? 'Message deleted' : '${message['body']}',
                style: TextStyle(fontSize: 14.5, height: 1.35, color: deleted ? AppColors.textMuted : AppColors.textDark, fontStyle: deleted ? FontStyle.italic : FontStyle.normal),
              ),
              const SizedBox(height: 3),
              Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(DateLabels.time(at), style: const TextStyle(fontSize: 10.5, color: AppColors.textMuted)),
                  if (mine && !deleted) ...[
                    const SizedBox(width: 4),
                    Icon(read ? Icons.done_all : Icons.done, size: 14, color: read ? AppColors.progressActive : AppColors.textMuted, semanticLabel: read ? 'Read' : 'Sent'),
                  ],
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}
