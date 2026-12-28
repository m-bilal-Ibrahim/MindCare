import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_animate/flutter_animate.dart';
import 'package:provider/provider.dart';

import '../../providers/checkin_provider.dart';
import '../../providers/notifications_provider.dart';
import '../../providers/profile_provider.dart';
import '../../providers/therapy_provider.dart';
import '../../widgets/care/meeting_widgets.dart';
import '../../widgets/common/bottom_nav_bar.dart';
import '../../widgets/common/sos_button.dart';
import '../../widgets/home/home_tab_skeleton.dart';
import '../../widgets/motion/motion.dart';
import '../care/browse_therapists_screen.dart';
import 'circles_screen.dart';
import 'home_screen.dart';
import 'profile_screen.dart';
import 'pulse_screen.dart';

class HomeShell extends StatefulWidget {
  const HomeShell({super.key});

  /// The longest the skeleton covers a tab. The server can take a minute to
  /// wake up, and nothing on these tabs should be out of reach that long.
  static const maxSkeleton = Duration(seconds: 3);

  @override
  State<HomeShell> createState() => _HomeShellState();
}

class _HomeShellState extends State<HomeShell> {
  int _index = 0;
  bool _waitedEnough = false;
  Timer? _limit;

  @override
  void initState() {
    super.initState();
    _limit = Timer(HomeShell.maxSkeleton, () => setState(() => _waitedEnough = true));
    // Name and photo for the greeting, also after a resumed session.
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      context.read<ProfileProvider>().ensureLoaded();
      context.read<CheckinProvider>().load();
      context.read<TherapyProvider>()
        ..load()
        ..refreshConversations();
      context.read<NotificationsProvider>().load();
    });
    _meetings = Timer.periodic(const Duration(seconds: 30), (_) => _checkMeetings());
  }

  Timer? _meetings;
  int _checks = 0;
  final Set<int> _announced = {};

  /// Pops up a session once, when it becomes joinable while the App is open.
  Future<void> _checkMeetings() async {
    final therapy = context.read<TherapyProvider>();
    // Picks up a confirmation or new time every few minutes.
    _checks++;
    if (_checks.isEven) therapy.refreshConversations(); // unread badge, once a minute
    if (_checks % 6 == 0) await therapy.load();
    if (!mounted) return;
    final now = DateTime.now();
    final due = therapy.openSessions.where((s) => canJoinNow(s, now) && !_announced.contains(s['id'])).firstOrNull;
    if (due == null) return;
    _announced.add(due['id'] as int);
    await showMeetingPopup(context, due);
  }

  static const _tabs = [HomeScreen(), BrowseTherapistsScreen(), PulseScreen(), CirclesScreen(), ProfileScreen()];

  @override
  void dispose() {
    _limit?.cancel();
    _meetings?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final profile = context.watch<ProfileProvider>().profile;
    final skeleton = !_waitedEnough && !profile.hasData && profile.error == null && _index != 3;

    return Scaffold(
      body: Stack(
        children: [
          Motion.reduced(context)
              ? IndexedStack(index: _index, children: _tabs)
              : IndexedStack(index: _index, children: _tabs)
                    .animate(key: ValueKey(_index))
                    .fadeIn(duration: 320.ms, curve: Motion.easeOut)
                    .moveY(begin: 14, end: 0, duration: 420.ms, curve: Motion.easeOut),
          Positioned.fill(
            child: IgnorePointer(
              ignoring: !skeleton,
              child: AnimatedSwitcher(
                duration: const Duration(milliseconds: 350),
                child: skeleton ? HomeTabSkeleton(key: ValueKey(_index), tab: _index) : const SizedBox.shrink(),
              ),
            ),
          ),
          // Browse, Circles, and Profile screens each render their own
          // SOS button in their scrollable content, so skip the
          // shell-level one on those tabs to avoid a duplicate. The
          // skeleton covers theirs, so show it here meanwhile.
          if (skeleton || (_index != 1 && _index != 3 && _index != 4)) const Positioned(right: 16, bottom: 78, child: SosButton()),
        ],
      ),
      bottomNavigationBar: BottomNavBar(currentIndex: _index, onTap: (i) => setState(() => _index = i)),
    );
  }
}
