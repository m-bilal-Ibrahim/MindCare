import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../widgets/motion/motion.dart';
import '../../core/services/api_client.dart';
import '../../core/services/chat_api.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/date_labels.dart';
import '../../main.dart';
import '../../providers/aida_chat_provider.dart';
import '../../widgets/chat/chat_bubble.dart';
import '../../widgets/common/skeleton.dart';
import '../../widgets/profile/profile_widgets.dart';

/// Past Aida chats (kept 30 days after the last message), newest first.
class AidaHistoryScreen extends StatefulWidget {
  const AidaHistoryScreen({super.key});

  @override
  State<AidaHistoryScreen> createState() => _AidaHistoryScreenState();
}

class _AidaHistoryScreenState extends State<AidaHistoryScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) context.read<AidaChatProvider>().loadHistory();
    });
  }

  Future<void> _delete(ChatConversation c) async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (d) => AlertDialog(
        backgroundColor: AppColors.background,
        title: const Text(
          'Delete this chat?',
          style: TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark),
        ),
        content: Text('Its messages are removed for good.', style: AppTextStyles.body(size: 14)),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(d, false),
            child: const Text('Keep', style: TextStyle(color: AppColors.textMuted)),
          ),
          TextButton(
            onPressed: () => Navigator.pop(d, true),
            child: const Text(
              'Delete',
              style: TextStyle(color: AppColors.sos, fontWeight: FontWeight.w700),
            ),
          ),
        ],
      ),
    );
    if (ok != true || !mounted) return;
    final error = await context.read<AidaChatProvider>().deleteConversation(c.id);
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(error?.message ?? 'Chat deleted.')));
  }

  @override
  Widget build(BuildContext context) {
    final chat = context.watch<AidaChatProvider>();
    final h = chat.history;
    final list = h.data;
    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(24, 8, 24, 32),
          children: cascade([
            const ProfileTopBar(label: 'PAST CHATS'),
            const SizedBox(height: 8),
            Text('Your chats with Aida.', style: AppTextStyles.heading(size: 26)),
            const SizedBox(height: 6),
            Text('Kept for 30 days after the last message.', style: AppTextStyles.body()),
            const SizedBox(height: 20),
            if (list == null && h.error != null)
              ProfileErrorCard(message: h.error!, sessionExpired: h.sessionExpired, onRetry: chat.loadHistory)
            else if (list == null)
              const Shimmer(child: Column(children: [SkeletonBox(height: 64, radius: 18), SizedBox(height: 10), SkeletonBox(height: 64, radius: 18)]))
            else if (list.isEmpty)
              Text('No chats yet.', style: AppTextStyles.body())
            else
              for (final c in list)
                Padding(
                  padding: const EdgeInsets.only(bottom: 10),
                  child: Material(
                    color: Colors.white,
                    borderRadius: BorderRadius.circular(18),
                    clipBehavior: Clip.antiAlias,
                    child: ListTile(
                      title: Text(
                        c.createdAt == null ? 'Chat' : '${DateLabels.day(c.createdAt!)} · ${DateLabels.time(c.createdAt!)}',
                        style: const TextStyle(fontWeight: FontWeight.w600, color: AppColors.textDark),
                      ),
                      subtitle: Text('${c.messageCount} messages${c.isOpen ? ' · open' : ''}'),
                      trailing: IconButton(
                        tooltip: 'Delete chat',
                        icon: const Icon(Icons.delete_outline, color: AppColors.textMuted),
                        onPressed: () => _delete(c),
                      ),
                      onTap: () => Navigator.of(context).push(
                        MaterialPageRoute(
                          builder: (_) => MobileFrame(child: _PastChatScreen(id: c.id)),
                        ),
                      ),
                    ),
                  ),
                ),
          ]),
        ),
      ),
    );
  }
}

/// One past chat, read only.
class _PastChatScreen extends StatefulWidget {
  const _PastChatScreen({required this.id});
  final int id;

  @override
  State<_PastChatScreen> createState() => _PastChatScreenState();
}

class _PastChatScreenState extends State<_PastChatScreen> {
  late final Future<ChatConversation> _load = context.read<AidaChatProvider>().openConversation(widget.id);

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: FutureBuilder<ChatConversation>(
          future: _load,
          builder: (context, snap) {
            final error = snap.error;
            return ListView(
              padding: const EdgeInsets.fromLTRB(16, 8, 16, 32),
              children: cascade([
                const ProfileTopBar(label: 'PAST CHAT'),
                const SizedBox(height: 12),
                if (error != null)
                  Text(error is ApiException ? error.message : 'Something went wrong. Please try again.', style: AppTextStyles.body())
                else if (!snap.hasData)
                  const Shimmer(child: Column(children: [SkeletonBox(height: 56, radius: 20), SizedBox(height: 12), SkeletonBox(height: 80, radius: 20)]))
                else
                  for (final m in snap.data!.messages) ChatBubble(text: m.text, isUser: m.fromUser),
              ]),
            );
          },
        ),
      ),
    );
  }
}
