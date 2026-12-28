import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/theme/app_colors.dart';
import '../../main.dart';
import '../../models/therapy_data.dart';
import '../../providers/therapy_provider.dart';
import '../../screens/messaging/messages_screen.dart';
import '../care/therapist_card.dart';

/// A psychologist's photo in a chat: initials until it has loaded, or when
/// the directory no longer lists them.
class ChatAvatar extends StatefulWidget {
  const ChatAvatar({super.key, required this.psychologistId, required this.name, this.radius = 20});
  final int psychologistId;
  final String name;
  final double radius;

  @override
  State<ChatAvatar> createState() => _ChatAvatarState();
}

class _ChatAvatarState extends State<ChatAvatar> {
  Therapist? _profile;

  @override
  void initState() {
    super.initState();
    context.read<TherapyProvider>().profileOf(widget.psychologistId).then((p) {
      if (mounted && p != null) setState(() => _profile = p);
    });
  }

  @override
  Widget build(BuildContext context) =>
      TherapistAvatar(therapist: _profile ?? Therapist(id: widget.psychologistId, name: widget.name), radius: widget.radius);
}

/// The number of unread messages in a small pill.
class UnreadBadge extends StatelessWidget {
  const UnreadBadge({super.key, required this.count});
  final int count;

  @override
  Widget build(BuildContext context) => Container(
        constraints: const BoxConstraints(minWidth: 20),
        height: 20,
        padding: const EdgeInsets.symmetric(horizontal: 6),
        alignment: Alignment.center,
        decoration: BoxDecoration(color: AppColors.progressActive, borderRadius: BorderRadius.circular(10)),
        child: Text(count > 99 ? '99+' : '$count', style: const TextStyle(color: Colors.white, fontSize: 11, fontWeight: FontWeight.w700)),
      );
}

/// Round chat button that opens Messages, with the unread count on it.
class MessagesButton extends StatelessWidget {
  const MessagesButton({super.key});

  @override
  Widget build(BuildContext context) {
    final unread = context.select<TherapyProvider, int>((t) => t.unreadMessages);
    return Stack(
      clipBehavior: Clip.none,
      children: [
        Material(
          color: Colors.white,
          shape: const CircleBorder(),
          child: IconButton(
            tooltip: unread == 0 ? 'Messages' : 'Messages, $unread unread',
            style: IconButton.styleFrom(tapTargetSize: MaterialTapTargetSize.shrinkWrap),
            constraints: const BoxConstraints.tightFor(width: 42, height: 42),
            padding: EdgeInsets.zero,
            onPressed: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => const MobileFrame(child: MessagesScreen()))),
            icon: const Icon(Icons.chat_bubble_outline, color: AppColors.textDark, size: 19),
          ),
        ),
        if (unread > 0) Positioned(top: -5, right: -5, child: ExcludeSemantics(child: UnreadBadge(count: unread))),
      ],
    );
  }
}
