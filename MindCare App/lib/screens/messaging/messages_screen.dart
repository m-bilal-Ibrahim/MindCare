import 'dart:async';

import 'package:flutter/material.dart';

import '../../core/services/api_client.dart';
import '../../core/theme/app_colors.dart';
import '../../core/utils/app_feedback.dart';
import '../../core/utils/date_labels.dart';
import '../../main.dart';
import '../../widgets/common/async_view.dart';
import '../../widgets/common/page_skeletons.dart';
import '../../widgets/common/load_more.dart';
import '../sos/sos_screen.dart';

/// Conversations with psychologists (/messaging/), current one first.
class MessagesScreen extends StatelessWidget {
  const MessagesScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.background,
      appBar: AppBar(backgroundColor: AppColors.background, title: const Text('Messages')),
      body: AsyncView<List<Map<String, dynamic>>>(
      skeleton: const ListSkeleton(leading: 0),
        load: () async => rowsOf(await ApiClient.instance.get('/messaging/conversations/')),
        builder: (context, conversations, reload) => conversations.isEmpty
            ? const Center(child: MessageView(text: 'No messages yet. A conversation opens once a psychologist accepts your request.', icon: Icons.chat_bubble_outline))
            : ListView(
                padding: const EdgeInsets.all(20),
                children: [
                  for (final c in conversations)
                    Card(
                      color: Colors.white,
                      child: ListTile(
                        title: Text('${(c['other_party'] as Map<String, dynamic>)['name']}'),
                        subtitle: Text(c['can_send'] == true ? 'Your psychologist' : 'Read only: care has ended'),
                        trailing: (c['unread_count'] as int? ?? 0) > 0 ? Badge(label: Text('${c['unread_count']}')) : const Icon(Icons.chevron_right),
                        onTap: () async {
                          await Navigator.of(context).push(MaterialPageRoute(builder: (_) => MobileFrame(child: ConversationScreen(id: c['id'] as int))));
                          await reload();
                        },
                      ),
                    ),
                ],
              ),
      ),
    );
  }
}

/// One conversation. Polled every 10 s while open (no push).
class ConversationScreen extends StatefulWidget {
  const ConversationScreen({super.key, required this.id});
  final int id;

  @override
  State<ConversationScreen> createState() => _ConversationScreenState();
}

class _ConversationScreenState extends State<ConversationScreen> {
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
      final conversation = _conversation ?? await ApiClient.instance.get('$_base/') as Map<String, dynamic>;
      final page = await ApiClient.instance.get('$_base/messages/', query: {'limit': '50'}) as Map<String, dynamic>;
      final messages = rowsOf(page);
      if (_messages.isEmpty) _olderCursor = page['next_before'];
      if (messages.any((m) => m['is_mine'] != true && m['read_at'] == null)) await ApiClient.instance.post('$_base/read/', const {});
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
      final page = await ApiClient.instance.get('$_base/messages/', query: {'limit': '50', 'before': '$_olderCursor'}) as Map<String, dynamic>;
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
    if (body.isEmpty) return;
    setState(() => _sending = true);
    if (await runAction(context, () => ApiClient.instance.post('$_base/messages/', {'body': body}))) _input.clear();
    if (mounted) setState(() => _sending = false);
    await _load();
  }

  Future<void> _delete(Map<String, dynamic> m) async {
    if (m['can_delete'] != true) return;
    if (await runAction(context, () => ApiClient.instance.delete('$_base/messages/${m['id']}/'), success: 'Message deleted.')) {
      m['is_deleted'] = true; // older pages aren't fetched again
      await _load();
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = _conversation;
    return Scaffold(
      backgroundColor: AppColors.background,
      appBar: AppBar(backgroundColor: AppColors.background, title: Text(c == null ? 'Messages' : '${(c['other_party'] as Map<String, dynamic>)['name']}')),
      body: SafeArea(
        child: c == null
            ? (_error == null ? const ConversationSkeleton() : MessageView(text: _error!, icon: Icons.cloud_off_outlined, actionLabel: 'Try again', onAction: _load))
            : Column(
                children: [
                  if (_error != null) Text(_error!, style: const TextStyle(color: AppColors.sos, fontSize: 12)),
                  Expanded(
                    child: _messages.isEmpty
                        ? const Center(child: MessageView(text: 'No messages yet. Say hello.', icon: Icons.chat_bubble_outline))
                        : LoadMore(onLoadMore: _loadOlder, child: ListView.builder(
                            reverse: true, // newest first from the server
                            padding: const EdgeInsets.all(16),
                            itemCount: _messages.length,
                            itemBuilder: (context, i) {
                              final m = _messages[i];
                              final mine = m['is_mine'] == true;
                              final at = DateTime.parse(m['created_at'] as String).toLocal();
                              return Align(
                                alignment: mine ? Alignment.centerRight : Alignment.centerLeft,
                                child: GestureDetector(
                                  onLongPress: () => _delete(m),
                                  child: Container(
                                    constraints: const BoxConstraints(maxWidth: 280),
                                    margin: const EdgeInsets.only(bottom: 8),
                                    padding: const EdgeInsets.all(12),
                                    decoration: BoxDecoration(color: mine ? const Color(0xFFDCEAE2) : Colors.white, borderRadius: BorderRadius.circular(16)),
                                    child: Column(
                                      crossAxisAlignment: CrossAxisAlignment.start,
                                      children: [
                                        Text(m['is_deleted'] == true ? 'Message deleted' : '${m['body']}'),
                                        Text(DateLabels.ago(at), style: const TextStyle(fontSize: 10, color: AppColors.textMuted)),
                                      ],
                                    ),
                                  ),
                                ),
                              );
                            },
                          )),
                  ),
                  Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 16),
                    child: Row(
                      children: [
                        Expanded(child: Text('${c['safety_notice'] ?? ''}', style: const TextStyle(fontSize: 11, color: AppColors.textMuted))),
                        TextButton(
                          onPressed: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => const MobileFrame(child: SosScreen()))),
                          child: const Text('SOS', style: TextStyle(color: AppColors.sos, fontWeight: FontWeight.w700)),
                        ),
                      ],
                    ),
                  ),
                  if (c['can_send'] == true)
                    Padding(
                      padding: const EdgeInsets.fromLTRB(16, 0, 16, 12),
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.end,
                        children: [
                          Expanded(child: TextField(controller: _input, minLines: 1, maxLines: 4, maxLength: 2000, decoration: const InputDecoration(hintText: 'Write a message'))),
                          IconButton(onPressed: _sending ? null : _send, icon: const Icon(Icons.send), tooltip: 'Send'),
                        ],
                      ),
                    )
                  else
                    const Padding(padding: EdgeInsets.all(16), child: Text('This conversation is read-only because care with this psychologist has ended.', textAlign: TextAlign.center)),
                ],
              ),
      ),
    );
  }
}
