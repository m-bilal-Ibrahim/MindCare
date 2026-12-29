import 'dart:async';

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/constants/features.dart';
import '../../widgets/motion/page_band.dart';
import '../../widgets/motion/motion.dart';
import '../../core/services/api_client.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../main.dart';
import '../../models/community_data.dart';
import '../../providers/circles_provider.dart';
import '../../widgets/circles/circle_tag_card.dart';
import '../../widgets/circles/creator_card.dart';
import '../../widgets/common/page_skeletons.dart';
import '../profile/profile_privacy_screen.dart';
import '../../widgets/circles/post_card.dart';
import '../../widgets/circles/post_options_sheet.dart';
import '../../widgets/wellness/wellness_widgets.dart' show WellnessError, WellnessMessage, WellnessPill;
import '../circles/blocked_people_screen.dart';
import '../circles/circle_detail_screen.dart';
import '../circles/create_circle_screen.dart';
import '../circles/create_post_screen.dart';
import '../circles/creator_application_screen.dart';
import '../circles/post_detail_screen.dart';
import '../sos/peer_talk_screen.dart';
import '../../widgets/common/load_more.dart';

class CirclesScreen extends StatefulWidget {
  const CirclesScreen({super.key});

  @override
  State<CirclesScreen> createState() => _CirclesScreenState();
}

class _CirclesScreenState extends State<CirclesScreen> {
  bool _discover = false;
  final _search = TextEditingController();
  Timer? _debounce;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) context.read<CirclesProvider>().ensureLoaded();
    });
  }

  @override
  void dispose() {
    _debounce?.cancel();
    _search.dispose();
    super.dispose();
  }

  Future<void> _push(Widget screen) async {
    await Navigator.of(context).push(MaterialPageRoute(builder: (_) => MobileFrame(child: screen)));
    if (mounted) context.read<CirclesProvider>().refreshAll();
  }

  Future<void> _react(Post post, Reaction r) async {
    final p = context.read<CirclesProvider>();
    final on = !post.myReactions.contains(r);
    p.replacePost(post.withReaction(r, on));
    try {
      await p.api.react(post.id, r, on);
    } on ApiException catch (e) {
      p.replacePost(post);
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.message)));
    }
  }

  Future<void> _options(Post post) async {
    final p = context.read<CirclesProvider>();
    final isCreator = p.mine.data?.any((c) => c.id == post.circleId && c.isCreator) ?? false;
    final action = await showContentOptions(context, api: p.api, target: ReportTarget.post, id: post.id, author: post.author, viewerIsCreator: isCreator);
    if (action == ContentAction.hidden || action == ContentAction.deleted) p.removePost(post.id);
    if (action == ContentAction.blocked || action == ContentAction.removedMember) p.loadFeed();
  }

  void _menu() {
    final me = context.read<CirclesProvider>().me.data;
    showModalBottomSheet(
      context: context,
      backgroundColor: Colors.transparent,
      builder: (sheet) => SafeArea(
        child: Material(
          color: Colors.white,
          borderRadius: BorderRadius.circular(24),
          clipBehavior: Clip.antiAlias,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              if (me?.canCreate ?? false)
                ListTile(
                  leading: const Icon(Icons.add_circle_outline, color: AppColors.textDark),
                  title: const Text('Start a circle'),
                  onTap: () {
                    Navigator.pop(sheet);
                    _push(const CreateCircleScreen());
                  },
                ),
              ListTile(
                leading: const Icon(Icons.verified_outlined, color: AppColors.textDark),
                title: const Text('Become a creator'),
                onTap: () {
                  Navigator.pop(sheet);
                  _push(const CreatorApplicationScreen());
                },
              ),
              ListTile(
                leading: const Icon(Icons.block, color: AppColors.textDark),
                title: const Text('Blocked people'),
                onTap: () {
                  Navigator.pop(sheet);
                  _push(const BlockedPeopleScreen());
                },
              ),
            ],
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) => LoadMore(
        onLoadMore: () {
          if (!_discover) context.read<CirclesProvider>().loadMoreFeed();
        },
        child: _page(context),
      );

  Widget _page(BuildContext context) {
    final p = context.watch<CirclesProvider>();
    final ban = p.me.data?.ban;
    // The same for every circle, so once is enough here.
    final notice = [...?p.mine.data, ...?p.discover.data].map((c) => c.psychologistsNotice).where((n) => n.isNotEmpty).firstOrNull;

    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        bottom: false,
        child: RefreshIndicator(
          color: AppColors.progressActive,
          onRefresh: p.refreshAll,
          child: ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.fromLTRB(24, 16, 24, 110),
            children: cascade([
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text('CIRCLES', style: AppTextStyles.label()),
                      ],
                    ),
                  ),
                  IconButton(
                    tooltip: 'More',
                    onPressed: _menu,
                    icon: const Icon(Icons.more_horiz, color: AppColors.textDark),
                  ),
                  Semantics(
                    button: true,
                    label: 'New post',
                    child: GestureDetector(
                      onTap: ban != null ? null : () => _push(const CreatePostScreen()),
                      child: Container(
                        width: 42,
                        height: 42,
                        decoration: BoxDecoration(color: ban != null ? AppColors.textLabel : AppColors.textDark, shape: BoxShape.circle),
                        child: const Icon(Icons.add, color: Colors.white, size: 20),
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              const PageBand(
                title: "You're not alone in it.",
                subtitle: 'People who get it, in small circles.',
                colors: BandColors.circles,
                icons: [Icons.groups_outlined, Icons.favorite_border, Icons.forum_outlined],
              ),
              const SizedBox(height: 16),
              if (ban != null) BanBanner(ban: ban),
              if (Features.peerTalk) ...[
              GestureDetector(
                onTap: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => const MobileFrame(child: PeerTalkScreen()))),
                child: Container(
                  padding: const EdgeInsets.all(16),
                  decoration: BoxDecoration(color: AppColors.infoBoxBackground, borderRadius: BorderRadius.circular(20)),
                  child: Row(
                    children: [
                      Container(
                        width: 44,
                        height: 44,
                        decoration: BoxDecoration(color: AppColors.infoBoxText, borderRadius: BorderRadius.circular(14)),
                        child: const Icon(Icons.graphic_eq, color: Colors.white, size: 20),
                      ),
                      const SizedBox(width: 14),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            const Text(
                              'Need to talk to someone?',
                              style: TextStyle(fontWeight: FontWeight.w700, fontSize: 15, color: AppColors.infoBoxText),
                            ),
                            const SizedBox(height: 3),
                            Text(
                              'Post an anonymous note. One listener accepts · voices are masked.',
                              style: TextStyle(fontSize: 12, color: AppColors.infoBoxText.withValues(alpha: 0.85)),
                            ),
                          ],
                        ),
                      ),
                      const Icon(Icons.chevron_right, color: AppColors.infoBoxText),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 22),
              ],
              if (p.me.data != null && ban == null) ...[
                CreatorCard(
                  me: p.me.data!,
                  onOpen: (step) => _push(switch (step) {
                    CreatorStep.apply => const CreatorApplicationScreen(),
                    CreatorStep.startCircle => const CreateCircleScreen(),
                    CreatorStep.makePublic => const ProfilePrivacyScreen(),
                  }),
                ),
                const SizedBox(height: 22),
              ] else if (p.me.data == null && p.me.error == null) ...[
                const ListSkeleton(count: 1, leading: 44),
                const SizedBox(height: 10),
              ],
              if (notice != null) SafetyNoticeBox(text: notice),
              Text('YOUR CIRCLES', style: AppTextStyles.label()),
              const SizedBox(height: 12),
              _myCircles(p),
              const SizedBox(height: 22),
              Row(
                children: [
                  WellnessPill(label: 'Feed', selected: !_discover, onTap: () => setState(() => _discover = false)),
                  const SizedBox(width: 8),
                  WellnessPill(label: 'Discover', selected: _discover, onTap: () => setState(() => _discover = true)),
                ],
              ),
              const SizedBox(height: 14),
              ...(_discover ? _discoverList(p) : _feed(p)),
            ]),
          ),
        ),
      ),
    );
  }

  Widget _myCircles(CirclesProvider p) {
    final list = p.mine.data;
    if (list == null && p.mine.error != null) {
      return Text(p.mine.error!, style: AppTextStyles.body(size: 13));
    }
    if (list == null) return const SizedBox(height: 172, child: MyCirclesSkeleton());
    if (list.isEmpty) {
      return Text("You haven't joined a circle yet. Find one in Discover.", style: AppTextStyles.body(size: 13));
    }
    return SizedBox(
      height: 172,
      child: ListView.separated(
        scrollDirection: Axis.horizontal,
        itemCount: list.length,
        separatorBuilder: (_, __) => const SizedBox(width: 14),
        itemBuilder: (_, i) => CircleTagCard(
          circle: list[i],
          onTap: () => _push(CircleDetailScreen(id: list[i].id, preview: list[i])),
        ),
      ),
    );
  }

  List<Widget> _feed(CirclesProvider p) {
    final posts = p.feed.data;
    if (posts == null && p.feed.error != null) {
      return [WellnessError(message: p.feed.error!, sessionExpired: p.feed.sessionExpired, onRetry: p.loadFeed)];
    }
    if (posts == null) return const [PostsSkeleton()];
    if (posts.isEmpty) {
      return const [
        WellnessMessage(icon: Icons.forum_outlined, title: 'No posts yet', body: 'Posts from the circles you join appear here. You can be the first to share.'),
      ];
    }
    return [
      for (final post in posts)
        PostCard(
          post: post,
          onTap: () => _push(PostDetailScreen(post: post)),
          onReact: (r) => _react(post, r),
          onMoreTap: () => _options(post),
        ),
    ];
  }

  List<Widget> _discoverList(CirclesProvider p) {
    final list = p.discover.data;
    return [
      TextField(
        controller: _search,
        maxLength: 120,
        textInputAction: TextInputAction.search,
        onChanged: (text) {
          _debounce?.cancel();
          _debounce = Timer(const Duration(milliseconds: 400), () {
            if (mounted) p.loadDiscover(search: text);
          });
        },
        decoration: InputDecoration(
          counterText: '',
          hintText: 'Search circles',
          prefixIcon: const Icon(Icons.search, color: AppColors.textMuted),
          filled: true,
          fillColor: Colors.white,
          contentPadding: const EdgeInsets.symmetric(vertical: 14),
          border: OutlineInputBorder(
            borderRadius: BorderRadius.circular(14),
            borderSide: const BorderSide(color: AppColors.border),
          ),
          enabledBorder: OutlineInputBorder(
            borderRadius: BorderRadius.circular(14),
            borderSide: const BorderSide(color: AppColors.border),
          ),
        ),
      ),
      const SizedBox(height: 12),
      SingleChildScrollView(
        scrollDirection: Axis.horizontal,
        child: Row(
          children: [
            WellnessPill(label: 'All', selected: p.topic == null, onTap: () => p.loadDiscover(clearTopic: true)),
            for (final t in CircleTopic.values) ...[
              const SizedBox(width: 8),
              WellnessPill(
                label: t.label,
                selected: p.topic == t,
                onTap: () => p.loadDiscover(topic: t),
              ),
            ],
          ],
        ),
      ),
      const SizedBox(height: 14),
      if (list == null && p.discover.error != null)
        WellnessError(message: p.discover.error!, sessionExpired: p.discover.sessionExpired, onRetry: p.loadDiscover)
      else if (list == null)
        const CircleRowsSkeleton()
      else if (list.isEmpty)
        const WellnessMessage(icon: Icons.search_off, title: 'No circles found', body: 'Try another word or topic.')
      else
        for (final c in list)
          CircleRow(
            circle: c,
            onTap: () => _push(CircleDetailScreen(id: c.id, preview: c)),
          ),
    ];
  }
}
