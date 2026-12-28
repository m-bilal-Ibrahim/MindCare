import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../widgets/motion/motion.dart';
import '../../core/services/share_service.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/app_feedback.dart';
import '../../main.dart';
import '../../providers/account_provider.dart';
import '../../widgets/common/async_view.dart';
import '../../widgets/common/page_skeletons.dart';
import '../../widgets/common/sos_button.dart';
import '../../widgets/rewards/badge_tile.dart';
import '../../widgets/rewards/earn_today_tile.dart';
import '../../widgets/rewards/level_progress_card.dart';
import '../../widgets/rewards/streak_stats_row.dart';
import '../care/badge_detail_screen.dart';

class RewardsScreen extends StatelessWidget {
  const RewardsScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return AsyncView<void>(
      page: true,
      title: 'REWARDS',
      skeleton: const RewardsSkeleton(),
      load: () => context.read<AccountProvider>().loadRewards(),
      builder: (context, _, __) => _buildBody(context),
    );
  }

  Widget _buildBody(BuildContext context) {
    final provider = context.watch<AccountProvider>();

    Future<void> setEnabled(bool on) async => runAction(context, () => provider.setRewardsEnabled(on));

    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: Stack(
          children: [
            ListView(
              padding: const EdgeInsets.fromLTRB(24, 8, 24, 130),
              children: cascade([
                Row(
                  children: [
                    IconButton(
                      onPressed: () => Navigator.of(context).maybePop(),
                      icon: const Icon(Icons.chevron_left, color: AppColors.textDark),
                    ),
                    const Expanded(
                      child: Text(
                        'REWARDS',
                        textAlign: TextAlign.center,
                        style: TextStyle(letterSpacing: 1, color: AppColors.textLabel, fontWeight: FontWeight.w600, fontSize: 12),
                      ),
                    ),
                    if (provider.checkinStreak > 0)
                      IconButton(
                        onPressed: () => ShareService.instance.shareText(
                          "I'm on a ${provider.checkinStreak}-day check-in streak on MindCare, level ${provider.levelNumber}!",
                          subject: 'My MindCare progress',
                        ),
                        icon: const Icon(Icons.ios_share, size: 18, color: AppColors.textDark),
                      )
                    else
                      const SizedBox(width: 48),
                  ],
                ),
                const SizedBox(height: 8),
                if (!provider.rewardsEnabled)
                  MessageView(
                    text: 'Progress and rewards are switched off.',
                    icon: Icons.emoji_events_outlined,
                    actionLabel: 'Show my progress',
                    onAction: () => setEnabled(true),
                  )
                else ...[
                LevelProgressCard(
                  levelNumber: provider.levelNumber,
                  currentPoints: provider.currentPoints,
                  nextLevelPoints: provider.nextLevelPoints,
                ),
                const SizedBox(height: 14),
                StreakStatsRow(
                  streak: provider.checkinStreak,
                  sessions: provider.statsSessions,
                  exercises: provider.statsExercises,
                  journals: provider.statsJournals,
                ),
                const SizedBox(height: 22),
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Text('YOUR BADGES', style: AppTextStyles.label()),
                    Text('${provider.badgesUnlocked} / ${provider.badgesTotal}', style: AppTextStyles.body(size: 13)),
                  ],
                ),
                const SizedBox(height: 12),
                GridView.builder(
                  shrinkWrap: true,
                  physics: const NeverScrollableScrollPhysics(),
                  itemCount: provider.badges.length,
                  gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                    crossAxisCount: 3,
                    mainAxisSpacing: 12,
                    crossAxisSpacing: 12,
                    childAspectRatio: 0.95,
                  ),
                  itemBuilder: (context, index) {
                    final badge = provider.badges[index];
                    return GestureDetector(
                      onTap: () => Navigator.of(context).push(
                        MaterialPageRoute(builder: (_) => MobileFrame(child: BadgeDetailScreen(badge: badge))),
                      ),
                      child: BadgeTile(badge: badge),
                    );
                  },
                ),
                const SizedBox(height: 22),
                Text('EARN TODAY', style: AppTextStyles.label()),
                const SizedBox(height: 12),
                // Ticked off automatically when the activity really happens.
                ...provider.earnTasks.map((task) => EarnTodayTile(task: task)),
                const SizedBox(height: 22),
                Text('VOUCHERS', style: AppTextStyles.label()),
                const SizedBox(height: 8),
                if (provider.vouchers.isEmpty) Text('Discount vouchers unlock as you level up.', style: AppTextStyles.body(size: 13)),
                for (final v in provider.vouchers)
                  ListTile(
                    contentPadding: EdgeInsets.zero,
                    leading: const Icon(Icons.local_offer_outlined),
                    title: Text('${v['percent']}% off a session'),
                    subtitle: Text('${v['state']}'.replaceAll('_', ' ') + (provider.paymentsAvailable ? '' : ' · usable once payments are on')),
                  ),
                SwitchListTile(contentPadding: EdgeInsets.zero, title: const Text('Show my progress'), value: true, onChanged: setEnabled),
                ],
              ]),
            ),
            const Positioned(right: 0, bottom: 24, child: SosButton()),
          ],
        ),
      ),
    );
  }
}