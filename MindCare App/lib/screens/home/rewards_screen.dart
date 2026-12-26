import 'package:flutter/material.dart';

import '../../core/services/api_client.dart';
import '../../core/services/share_service.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/app_feedback.dart';
import '../../main.dart';
import '../../models/account_data.dart';
import '../../widgets/common/async_view.dart';
import '../../widgets/common/sos_button.dart';
import '../../widgets/rewards/badge_tile.dart';
import '../../widgets/rewards/level_progress_card.dart';
import '../care/badge_detail_screen.dart';

typedef _Data = ({Map<String, dynamic> me, List<Map<String, dynamic>> badges, List<Map<String, dynamic>> vouchers, bool payments});

/// Points, level, streak, badges and vouchers from /rewards/me/.
class RewardsScreen extends StatefulWidget {
  const RewardsScreen({super.key});

  @override
  State<RewardsScreen> createState() => _RewardsScreenState();
}

class _RewardsScreenState extends State<RewardsScreen> {
  int _version = 0;

  Future<_Data> _load() async {
    final api = ApiClient.instance;
    final me = await api.get('/rewards/me/') as Map<String, dynamic>;
    if (me['enabled'] != true) return (me: me, badges: <Map<String, dynamic>>[], vouchers: <Map<String, dynamic>>[], payments: false);
    final badges = rowsOf(await api.get('/rewards/me/badges/'));
    final vouchers = await api.get('/rewards/me/vouchers/') as Map<String, dynamic>;
    return (me: me, badges: badges, vouchers: rowsOf(vouchers['vouchers']), payments: vouchers['payments_available'] == true);
  }

  Future<void> _setEnabled(bool on) async {
    if (await runAction(context, () => ApiClient.instance.patch('/rewards/me/settings/', {'enabled': on})) && mounted) setState(() => _version++);
  }

  static RewardBadge _badge(Map<String, dynamic> b) {
    final earned = DateTime.tryParse(b['earned_at'] as String? ?? '')?.toLocal();
    return RewardBadge(
      icon: Icons.emoji_events_outlined,
      iconColor: AppColors.progressActive,
      name: '${b['title']}',
      unlocked: earned != null,
      description: '${b['description']}',
      criteria: '${b['description']}',
      unlockedDate: earned == null ? null : '${earned.day}/${earned.month}/${earned.year}',
    );
  }

  List<Widget> _body(_Data data) {
    final me = data.me;
    if (me['enabled'] != true) {
      return [MessageView(text: 'Progress and rewards are switched off.', icon: Icons.emoji_events_outlined, actionLabel: 'Show my progress', onAction: () => _setEnabled(true))];
    }
    final badges = data.badges.map(_badge).toList();
    final streak = me['current_streak'] as int? ?? 0;
    return [
      LevelProgressCard(levelNumber: me['level'] as int? ?? 1, currentPoints: me['xp'] as int? ?? 0, nextLevelPoints: me['next_level_xp'] as int?),
      const SizedBox(height: 14),
      Card(
        color: Colors.white,
        child: ListTile(
          leading: const Icon(Icons.local_fire_department, color: AppColors.progressActive),
          title: Text('$streak ${streak == 1 ? 'day' : 'days'} streak'),
          subtitle: Text('Longest ${me['longest_streak'] ?? 0} · ${me['points_today'] ?? 0} points today'),
          trailing: streak == 0
              ? null
              : IconButton(
                  icon: const Icon(Icons.ios_share, size: 18),
                  onPressed: () => ShareService.instance.shareText("I'm on a $streak-day streak on MindCare, level ${me['level']}!", subject: 'My MindCare progress'),
                ),
        ),
      ),
      const SizedBox(height: 22),
      Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Text('YOUR BADGES', style: AppTextStyles.label()),
          Text('${badges.where((b) => b.unlocked).length} / ${badges.length}', style: AppTextStyles.body(size: 13)),
        ],
      ),
      const SizedBox(height: 12),
      GridView.builder(
        shrinkWrap: true,
        physics: const NeverScrollableScrollPhysics(),
        itemCount: badges.length,
        gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(crossAxisCount: 3, mainAxisSpacing: 12, crossAxisSpacing: 12, childAspectRatio: 0.95),
        itemBuilder: (context, i) => GestureDetector(
          onTap: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => MobileFrame(child: BadgeDetailScreen(badge: badges[i])))),
          child: BadgeTile(badge: badges[i]),
        ),
      ),
      const SizedBox(height: 22),
      Text('VOUCHERS', style: AppTextStyles.label()),
      const SizedBox(height: 8),
      if (data.vouchers.isEmpty) Text('Discount vouchers unlock as you level up.', style: AppTextStyles.body(size: 13)),
      for (final v in data.vouchers)
        ListTile(
          contentPadding: EdgeInsets.zero,
          leading: const Icon(Icons.local_offer_outlined),
          title: Text('${v['percent']}% off a session'),
          subtitle: Text('${v['state']}'.replaceAll('_', ' ') + (data.payments ? '' : ' · usable once payments are on')),
        ),
      SwitchListTile(contentPadding: EdgeInsets.zero, title: const Text('Show my progress'), value: true, onChanged: _setEnabled),
    ];
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.background,
      appBar: AppBar(backgroundColor: AppColors.background, title: const Text('Rewards')),
      body: Stack(
        children: [
          ListView(
            padding: const EdgeInsets.fromLTRB(24, 8, 24, 130),
            children: [
              AsyncView<_Data>(
                key: ValueKey(_version),
                load: _load,
                builder: (context, data, _) => Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: _body(data)),
              ),
            ],
          ),
          const Positioned(right: 0, bottom: 24, child: SosButton()),
        ],
      ),
    );
  }
}
