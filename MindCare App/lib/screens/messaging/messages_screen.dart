import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../widgets/common/skeleton.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/app_feedback.dart';
import '../../core/utils/date_labels.dart';
import '../../main.dart';
import '../../providers/therapy_provider.dart';
import '../../widgets/common/async_view.dart';
import '../../widgets/common/page_skeletons.dart';
import '../../widgets/messaging/chat_avatar.dart';
import '../../widgets/motion/motion.dart';
import '../care/browse_therapists_screen.dart';
import 'conversation_screen.dart';
import 'enquiry_screen.dart';

/// Every conversation with a psychologist, newest first. The ones with former
/// psychologists stay here to read.
class MessagesScreen extends StatelessWidget {
  const MessagesScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.background,
      appBar: AppBar(
        backgroundColor: AppColors.background,
        title: Text('Messages', style: AppTextStyles.heading(size: 24)),
        actions: [
          IconButton(
            tooltip: 'Find a psychologist',
            onPressed: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => const MobileFrame(child: BrowseTherapistsScreen()))),
            icon: const Icon(Icons.person_search_outlined, color: AppColors.textDark),
          ),
          const SizedBox(width: 8),
        ],
      ),
      body: AsyncView<void>(
        skeleton: const ListSkeleton(leading: 52, circle: true, gap: 10, trailing: SkeletonBox(width: 40, height: 10, radius: 5)),
        load: () async {
          final therapy = context.read<TherapyProvider>();
          await Future.wait([therapy.loadConversations(), runQuietly(therapy.loadEnquiries)]);
        },
        builder: (context, _, reload) {
          final conversations = context.watch<TherapyProvider>().conversations;
          final enquiries = context.watch<TherapyProvider>().enquiries;
          return RefreshIndicator(
            color: AppColors.progressActive,
            onRefresh: reload,
            child: ListView(
              physics: const AlwaysScrollableScrollPhysics(),
              padding: const EdgeInsets.fromLTRB(20, 8, 20, 30),
              children: cascade([
                if (conversations.isEmpty && enquiries.isEmpty)
                  const Padding(
                    padding: EdgeInsets.only(top: 60),
                    child: MessageView(text: 'No messages yet. A chat opens once a psychologist accepts your request.', icon: Icons.chat_bubble_outline),
                  ),
                for (final (i, c) in conversations.indexed)
                  Reveal(
                    key: ValueKey(c['id']),
                    index: i < 8 ? i : 0,
                    step: 45,
                    child: _ChatRow(
                      conversation: c,
                      onTap: () async {
                        await Navigator.of(context).push(MaterialPageRoute(builder: (_) => MobileFrame(child: ConversationScreen(id: c['id'] as int))));
                        await reload();
                      },
                    ),
                  ),
                if (enquiries.isNotEmpty) ...[
                  Padding(padding: const EdgeInsets.fromLTRB(4, 12, 4, 10), child: Text('ENQUIRIES', style: AppTextStyles.label())),
                  for (final e in enquiries)
                    _ChatRow(
                      key: ValueKey('enquiry-${e['id']}'),
                      conversation: e,
                      onTap: () async {
                        await Navigator.of(context).push(MaterialPageRoute(builder: (_) => MobileFrame(child: EnquiryScreen(id: e['id'] as int))));
                        await reload();
                      },
                    ),
                ],
              ]),
            ),
          );
        },
      ),
    );
  }
}

class _ChatRow extends StatelessWidget {
  const _ChatRow({super.key, required this.conversation, required this.onTap});
  final Map<String, dynamic> conversation;
  final VoidCallback onTap;

  static String _when(DateTime t) => DateUtils.isSameDay(t, DateTime.now()) ? DateLabels.time(t) : DateLabels.day(t);

  @override
  Widget build(BuildContext context) {
    final other = conversation['other_party'] as Map<String, dynamic>;
    final unread = conversation['unread_count'] as int? ?? 0;
    final enquiry = conversation['status'] as String?; // conversations have none
    final current = conversation['can_send'] == true;
    final last = DateTime.tryParse(conversation['last_message_at'] as String? ?? '')?.toLocal();
    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: PressScale(
        onTap: onTap,
        child: Container(
          padding: const EdgeInsets.all(14),
          decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(20)),
          child: Row(
            children: [
              ChatAvatar(psychologistId: (other['id'] ?? other['psychologist_id']) as int, name: '${other['name']}', radius: 26),
              const SizedBox(width: 14),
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
                    const SizedBox(height: 4),
                    // The server never puts message text in the list.
                    Text(
                      unread > 0
                          ? '$unread new ${unread == 1 ? 'message' : 'messages'}'
                          : enquiry != null
                              ? (enquiry == 'open' ? 'Enquiry' : 'Enquiry · declined')
                          : current
                              ? 'Your psychologist'
                              : 'Past psychologist · read only',
                      style: AppTextStyles.body(size: 13, color: unread > 0 ? AppColors.progressActive : AppColors.textMuted, weight: unread > 0 ? FontWeight.w700 : FontWeight.w400),
                    ),
                  ],
                ),
              ),
              const SizedBox(width: 10),
              Column(
                crossAxisAlignment: CrossAxisAlignment.end,
                children: [
                  Text(last == null ? '' : _when(last), style: AppTextStyles.body(size: 12)),
                  const SizedBox(height: 6),
                  if (unread > 0) UnreadBadge(count: unread) else const SizedBox(height: 20),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}
