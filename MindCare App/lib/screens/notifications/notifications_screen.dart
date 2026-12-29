import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../widgets/common/page_skeletons.dart';
import '../../widgets/motion/motion.dart';
import '../../core/theme/app_colors.dart';
import '../../main.dart';
import '../../models/notification_data.dart';
import '../../providers/notifications_provider.dart';
import '../../widgets/circles/circle_tag_card.dart' show CircleRowsSkeleton;
import '../../widgets/notifications/notification_tile.dart';
import '../../widgets/common/load_more.dart';
import '../../widgets/wellness/wellness_widgets.dart' show WellnessError;
import '../care/browse_therapists_screen.dart';
import '../care/reminded_session_screen.dart';
import '../care/schedule_screen.dart';
import '../care/therapist_detail_screen.dart';
import '../care/your_program_screen.dart';
import '../home/progress_screen.dart';
import '../home/rewards_screen.dart';
import '../messaging/conversation_screen.dart';
import '../messaging/enquiry_screen.dart';
import '../circles/activity_detail_screen.dart';
import '../circles/creator_application_screen.dart';
import '../circles/post_detail_screen.dart';
import '../payments/payments_screen.dart';

class NotificationsScreen extends StatefulWidget {
  const NotificationsScreen({super.key});

  @override
  State<NotificationsScreen> createState() => _NotificationsScreenState();
}

class _NotificationsScreenState extends State<NotificationsScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) context.read<NotificationsProvider>().load();
    });
  }

  /// Marks it read, then opens what it is about.
  void _open(NotificationItem item) {
    context.read<NotificationsProvider>().markRead(item.id);
    final id = item.targetId;
    final Widget? screen = switch (item.targetType) {
      _ when item.type.startsWith('payment_') => const PaymentsScreen(),
      _ when item.type == 'care_plan_updated' => YourProgramScreen(planId: id),
      'community_post' when id != null => PostDetailScreen(postId: id),
      'community_activity' when id != null => ActivityDetailScreen(id: id),
      'community_application' => const CreatorApplicationScreen(),
      'session' when item.type == 'session_reminder' && id != null => RemindedSessionScreen(sessionId: id),
      'session' => const ScheduleScreen(),
      'conversation' when id != null => ConversationScreen(id: id),
      'enquiry' when id != null => EnquiryScreen(id: id),
      'care_relationship' when item.type == 'care_accepted' => const TherapistDetailScreen(),
      'care_relationship' => const BrowseTherapistsScreen(),
      'care_plan' => YourProgramScreen(planId: id),
      'progress_summary' => const ProgressScreen(),
      _ when item.type == 'level_up' || item.type == 'badge_earned' => const RewardsScreen(),
      _ => null,
    };
    // Today's check-in lives on Home, underneath this screen.
    if (item.targetType == 'check_in') Navigator.of(context).popUntil((route) => route.isFirst);
    if (screen != null) Navigator.of(context).push(MaterialPageRoute(builder: (_) => MobileFrame(child: screen)));
  }

  @override
  Widget build(BuildContext context) => LoadMore(onLoadMore: () => context.read<NotificationsProvider>().loadMore(), child: _page(context));

  Widget _page(BuildContext context) {
    final provider = context.watch<NotificationsProvider>();

    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: RefreshIndicator(
          color: AppColors.progressActive,
          onRefresh: provider.load,
          child: ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.fromLTRB(24, 8, 24, 30),
            children: cascade([
              Row(
                children: [
                  IconButton(
                    onPressed: () => Navigator.of(context).maybePop(),
                    icon: const Icon(Icons.chevron_left, color: AppColors.textDark),
                  ),
                  const Expanded(
                    child: Text(
                      'NOTIFICATIONS',
                      textAlign: TextAlign.center,
                      style: TextStyle(letterSpacing: 1, color: AppColors.textLabel, fontWeight: FontWeight.w600, fontSize: 12),
                    ),
                  ),
                  TextButton(
                    onPressed: provider.unreadCount == 0 ? null : () => context.read<NotificationsProvider>().markAllRead(),
                    child: Text(
                      'Mark all read',
                      style: TextStyle(
                        fontSize: 12,
                        fontWeight: FontWeight.w600,
                        color: provider.unreadCount == 0 ? AppColors.textMuted : AppColors.progressActive,
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 8),
              if (!provider.loaded && provider.error != null)
                WellnessError(message: provider.error!, sessionExpired: provider.sessionExpired, onRetry: provider.load)
              else if (!provider.loaded)
                const NotificationsSkeleton()
              else ...[
                if (provider.todayItems.isNotEmpty) ...[
                  const Padding(
                    padding: EdgeInsets.only(bottom: 10, left: 4),
                    child: Text('TODAY', style: TextStyle(letterSpacing: 1, color: AppColors.textLabel, fontWeight: FontWeight.w600, fontSize: 11)),
                  ),
                  ...provider.todayItems.map((item) => NotificationTile(item: item, onTap: () => _open(item))),
                  const SizedBox(height: 14),
                ],
                if (provider.earlierItems.isNotEmpty) ...[
                  const Padding(
                    padding: EdgeInsets.only(bottom: 10, left: 4),
                    child: Text('EARLIER', style: TextStyle(letterSpacing: 1, color: AppColors.textLabel, fontWeight: FontWeight.w600, fontSize: 11)),
                  ),
                  ...provider.earlierItems.map((item) => NotificationTile(item: item, onTap: () => _open(item))),
                ],
                if (provider.todayItems.isEmpty && provider.earlierItems.isEmpty)
                  const Padding(
                    padding: EdgeInsets.only(top: 60),
                    child: Column(
                      children: [
                        Icon(Icons.notifications_none, size: 40, color: AppColors.textMuted),
                        SizedBox(height: 12),
                        Text("You're all caught up.", style: TextStyle(color: AppColors.textMuted)),
                      ],
                    ),
                  ),
              ],
            ]),
          ),
        ),
      ),
    );
  }
}
