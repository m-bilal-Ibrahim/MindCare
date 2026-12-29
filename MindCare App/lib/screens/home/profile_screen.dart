import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../core/constants/features.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/app_feedback.dart';
import '../../main.dart';
import '../../core/services/api_client.dart';
import '../../models/profile_data.dart' show Gender;
import '../../providers/therapy_provider.dart';
import '../../providers/account_provider.dart';
import '../../models/account_data.dart';
import '../../providers/aida_chat_provider.dart';
import '../../providers/journal_provider.dart';
import '../../providers/motivation_provider.dart';
import '../../providers/premium_provider.dart';
import '../../providers/circles_provider.dart';
import '../../providers/checkin_provider.dart';
import '../../providers/notifications_provider.dart';
import '../../providers/profile_provider.dart';
import '../../providers/user_session_provider.dart';
import '../../providers/care_plan_provider.dart';
import '../../providers/wellness_provider.dart';
import '../../widgets/settings/text_size_dialog.dart';
import '../../widgets/common/sos_button.dart';
import '../../widgets/motion/motion.dart';
import '../../widgets/profile/complete_profile_card.dart';
import '../../widgets/profile/profile_header.dart';
import '../../widgets/profile/profile_list_section.dart';
import '../profile/personal_details_screen.dart';
import '../profile/profile_privacy_screen.dart';
import '../care/past_sessions_screen.dart';
import '../care/saved_psychologists_screen.dart';
import '../care/schedule_screen.dart';
import '../care/your_program_screen.dart';
import '../messaging/messages_screen.dart';
import '../care/therapist_detail_screen.dart';
import '../payments/payments_screen.dart';
import '../premium/journal_screen.dart';
import '../premium/outings_screen.dart';
import '../premium/premium_screen.dart';
import '../settings/notification_settings_screen.dart';
import '../settings/privacy_data_screen.dart';
import '../settings/wearables_screen.dart';
import '../wellness/wellness_library_screen.dart';
import 'rewards_screen.dart';

class ProfileScreen extends StatelessWidget {
  const ProfileScreen({super.key});

  Future<void> _confirmSignOut(BuildContext context) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        backgroundColor: AppColors.background,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
        title: const Text('Log out?', style: TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark)),
        content: Text("You'll need to sign in again to get back in.", style: AppTextStyles.body(size: 14)),
        actions: [
          TextButton(onPressed: () => Navigator.of(dialogContext).pop(false), child: const Text('Cancel', style: TextStyle(color: AppColors.textMuted))),
          TextButton(onPressed: () => Navigator.of(dialogContext).pop(true), child: const Text('Log out', style: TextStyle(color: AppColors.sos, fontWeight: FontWeight.w700))),
        ],
      ),
    );

    if (confirmed == true && context.mounted) {
      context.read<MotivationProvider>().reset();
      context.read<WellnessProvider>().reset();
      context.read<ProfileProvider>().reset();
      context.read<CirclesProvider>().reset();
      context.read<NotificationsProvider>().reset();
      context.read<CheckinProvider>().reset();
      context.read<JournalProvider>().reset();
      context.read<TherapyProvider>().reset();
      context.read<AccountProvider>().reset();
      context.read<AidaChatProvider>().reset();
      context.read<CarePlanProvider>().reset();
      await context.read<UserSessionProvider>().signOut();
      if (!context.mounted) return;
      Navigator.of(context).pushNamedAndRemoveUntil('/welcome', (route) => false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final session = context.watch<UserSessionProvider>();
    final displayName = session.fullName ?? 'You';
    final profile = context.watch<ProfileProvider>().profile;
    final me = profile.data;

    final profileItems = [
      ProfileListItem(
        icon: Icons.person_outline,
        title: 'Personal details',
        subtitle: me == null ? 'Name, photo, birthday, contact' : 'Others see you as ${me.isPublic ? me.fullName : me.pseudonym}',
      ),
      ProfileListItem(
        icon: Icons.visibility_outlined,
        title: 'Profile visibility',
        trailing: me == null ? null : (me.isPublic ? 'Public' : 'Private'),
        showDivider: false,
      ),
    ];
    const profileScreens = <Widget>[PersonalDetailsScreen(), ProfilePrivacyScreen()];

    final unreadMessages = context.select<TherapyProvider, int>((t) => t.unreadMessages);
    final premium = context.watch<PremiumProvider>();
    final careItems = [
      ProfileListItem(
        icon: Icons.terrain,
        title: 'Your therapist',
        subtitle: 'Profile, requests and booking',
      ),
      const ProfileListItem(icon: Icons.bookmark_added_outlined, title: 'Saved psychologists', subtitle: 'Book or contact them again'),
      const ProfileListItem(icon: Icons.bookmark_border, title: 'My sessions', subtitle: 'Upcoming, past and payment'),
      const ProfileListItem(icon: Icons.history, title: 'Past sessions', subtitle: 'And what your psychologist wrote for you'),
      ProfileListItem(icon: Icons.chat_bubble_outline, title: 'Messages', subtitle: 'All your chats, past psychologists too', trailing: unreadMessages == 0 ? null : '$unreadMessages new'),
      const ProfileListItem(icon: Icons.event_note_outlined, title: 'My care plan', subtitle: 'Tasks from your psychologist'),
      const ProfileListItem(icon: Icons.menu_book_outlined, title: 'My journal', subtitle: 'Private to you'),
      const ProfileListItem(icon: Icons.spa_outlined, title: 'Wellness library', subtitle: 'Reading, breathing, routines'),
      const ProfileListItem(icon: Icons.favorite_border, title: 'Saved', subtitle: 'What you kept from the library', showDivider: false),
    ];

    final premiumItems = [
      ProfileListItem(
        icon: Icons.workspace_premium_outlined,
        title: 'MindCare Premium',
        subtitle: premium.isPremium ? 'Active' : 'Coming soon',
      ),
      ProfileListItem(
        icon: Icons.directions_walk,
        title: 'Outing activities',
        subtitle: premium.isPremium ? 'Walks, coffee, meals, hikes' : 'Premium',
        showDivider: false,
      ),
    ];
    final premiumScreens = <Widget>[
      const PremiumScreen(),
      const OutingsScreen(),
    ];

    final accountItems = [
      const ProfileListItem(icon: Icons.watch_outlined, title: 'Wearables', subtitle: 'Not connected'),
      const ProfileListItem(icon: Icons.shield_outlined, title: 'Privacy & data', subtitle: 'What you share'),
      const ProfileListItem(icon: Icons.notifications_none, title: 'Reminders'),
      const ProfileListItem(icon: Icons.receipt_long_outlined, title: 'Payments', subtitle: 'Pay for sessions, receipts'),
    ];

    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        bottom: false,
        child: Stack(
          children: [
            ListView(
              padding: const EdgeInsets.fromLTRB(24, 16, 24, 110),
              children: cascade([
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    const Text('YOU', style: TextStyle(letterSpacing: 1, color: AppColors.textLabel, fontWeight: FontWeight.w600, fontSize: 12)),
                    Material(
                      color: Colors.white,
                      shape: const CircleBorder(),
                      child: IconButton(
                        tooltip: 'Text size',
                        style: IconButton.styleFrom(tapTargetSize: MaterialTapTargetSize.shrinkWrap),
                        constraints: const BoxConstraints.tightFor(width: 42, height: 42),
                        padding: EdgeInsets.zero,
                        onPressed: () => showTextSizeDialog(context),
                        icon: const Icon(Icons.format_size, color: AppColors.textDark, size: 20),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                GestureDetector(
                  onTap: () => Navigator.of(context).push(
                    MaterialPageRoute(builder: (_) => const MobileFrame(child: RewardsScreen())),
                  ),
                  child: _Header(
                    name: displayName,
                    gender: me?.gender,
                    loading: me == null && profile.loading,
                    photoUrl: me?.photoUrl,
                    onPhotoTap: () => Navigator.of(context).push(
                      MaterialPageRoute(builder: (_) => const MobileFrame(child: PersonalDetailsScreen())),
                    ),
                  ),
                ),
                const SizedBox(height: 22),
                const CompleteProfileCard(),
                const Text('PROFILE', style: TextStyle(letterSpacing: 1, color: AppColors.textLabel, fontWeight: FontWeight.w600, fontSize: 12)),
                const SizedBox(height: 12),
                ProfileListSection(
                  items: profileItems,
                  onItemTap: (index) => Navigator.of(context).push(
                    MaterialPageRoute(builder: (_) => MobileFrame(child: profileScreens[index])),
                  ),
                ),
                const SizedBox(height: 22),
                const Text('YOUR CARE', style: TextStyle(letterSpacing: 1, color: AppColors.textLabel, fontWeight: FontWeight.w600, fontSize: 12)),
                const SizedBox(height: 12),
                ProfileListSection(
                  items: careItems,
                  onItemTap: (index) {
                    final screens = <Widget>[
                      const TherapistDetailScreen(),
                      const SavedPsychologistsScreen(),
                      const ScheduleScreen(),
                      const PastSessionsScreen(),
                      const MessagesScreen(),
                      const YourProgramScreen(),
                      const JournalScreen(),
                      const WellnessLibraryScreen(),
                      const WellnessLibraryScreen(savedOnly: true),
                    ];
                    Navigator.of(context).push(MaterialPageRoute(builder: (_) => MobileFrame(child: screens[index])));
                  },
                ),
                const SizedBox(height: 22),
                if (Features.premium) ...[
                const Row(
                  children: [
                    Text('PREMIUM', style: TextStyle(letterSpacing: 1, color: AppColors.textLabel, fontWeight: FontWeight.w600, fontSize: 12)),
                    SizedBox(width: 8),
                    Icon(Icons.workspace_premium_outlined, size: 14, color: AppColors.amberSegment),
                  ],
                ),
                const SizedBox(height: 12),
                ProfileListSection(
                  items: premiumItems,
                  onItemTap: (index) {
                    Navigator.of(context).push(
                      MaterialPageRoute(builder: (_) => MobileFrame(child: premiumScreens[index])),
                    );
                  },
                ),
                const SizedBox(height: 22),
                ],
                const Text('ACCOUNT', style: TextStyle(letterSpacing: 1, color: AppColors.textLabel, fontWeight: FontWeight.w600, fontSize: 12)),
                const SizedBox(height: 12),
                ProfileListSection(
                  items: accountItems,
                  onItemTap: (index) {
                    switch (index) {
                      case 0:
                        Navigator.of(context).push(
                          MaterialPageRoute(builder: (_) => MobileFrame(child: WearablesScreen())),
                        );
                        break;
                      case 1:
                        Navigator.of(context).push(
                          MaterialPageRoute(builder: (_) => MobileFrame(child: PrivacyDataScreen())),
                        );
                        break;
                      case 2:
                        Navigator.of(context).push(
                          MaterialPageRoute(builder: (_) => MobileFrame(child: NotificationSettingsScreen())),
                        );
                        break;
                      case 3:
                        Navigator.of(context).push(
                          MaterialPageRoute(builder: (_) => const MobileFrame(child: PaymentsScreen())),
                        );
                        break;
                    }
                  },
                ),
                const SizedBox(height: 22),
                PressScale(
                  tint: AppColors.sos,
                  onTap: () => _confirmSignOut(context),
                  child: Container(
                    padding: const EdgeInsets.symmetric(vertical: 16),
                    decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(20)),
                    child: const Row(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        Icon(Icons.logout, size: 18, color: AppColors.sos),
                        SizedBox(width: 10),
                        Text('Log out', style: TextStyle(color: AppColors.sos, fontWeight: FontWeight.w700, fontSize: 14)),
                      ],
                    ),
                  ),
                ),
              ]),
            ),
            const Positioned(right: 16, bottom: 24, child: SosButton()),
          ],
        ),
      ),
    );
  }
}

/// The profile header with streak, level and sessions from the backend.
class _Header extends StatefulWidget {
  const _Header({required this.name, required this.gender, required this.loading, required this.photoUrl, required this.onPhotoTap});

  final String name;
  final bool loading;
  final Gender? gender;
  final String? photoUrl;
  final VoidCallback onPhotoTap;

  @override
  State<_Header> createState() => _HeaderState();
}

class _HeaderState extends State<_Header> {
  Map<String, dynamic> _rewards = const {};
  int _sessions = 0;
  bool _loadingStats = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final results = await Future.wait([
        ApiClient.instance.get('/rewards/me/'),
        ApiClient.instance.get('/appointments/sessions/', query: {'page_size': '50'}),
      ]);
      final rewards = results[0] as Map<String, dynamic>;
      final sessions = rowsOf(results[1]);
      if (!mounted) return;
      setState(() {
        _rewards = rewards;
        _sessions = sessions.where((s) => s['status'] == 'completed').length;
        _loadingStats = false;
      });
    } catch (_) {
      if (mounted) setState(() => _loadingStats = false);
      // Decoration only; the screens behind each tile report errors.
    }
  }

  @override
  Widget build(BuildContext context) => ProfileHeader(
        name: widget.name,
        gender: widget.gender,
        loading: widget.loading,
        photoUrl: widget.photoUrl,
        onPhotoTap: widget.onPhotoTap,
        levelBadge: 'Level ${_rewards['level'] ?? 1} · ${_rewards['xp'] ?? 0} points',
        streak: _rewards['current_streak'] as int? ?? 0,
        sessions: _sessions,
        statsLoading: _loadingStats,
        exercises: _rewards['exercises_completed'] as int?,
      );
}
