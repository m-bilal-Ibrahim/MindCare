import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../widgets/common/page_skeletons.dart';
import '../../widgets/motion/motion.dart';
import '../../core/services/api_client.dart';
import '../../core/services/community_api.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/date_labels.dart';
import '../../main.dart';
import '../../models/community_data.dart';
import '../../providers/circles_provider.dart';
import '../../widgets/circles/circle_tag_card.dart';
import '../../widgets/circles/post_card.dart';
import '../../widgets/circles/post_options_sheet.dart';
import '../../widgets/common/sos_button.dart';
import '../../widgets/wellness/wellness_widgets.dart' show WellnessError, WellnessMessage, WellnessPill;
import 'activity_detail_screen.dart';
import 'create_post_screen.dart';
import 'organise_activity_screen.dart';
import 'post_detail_screen.dart';

/// One circle: about, join / leave, posts and activities. Members only see
/// posts and activities.
class CircleDetailScreen extends StatefulWidget {
  const CircleDetailScreen({super.key, required this.id, this.preview});
  final int id;
  final Circle? preview;

  @override
  State<CircleDetailScreen> createState() => _CircleDetailScreenState();
}

class _CircleDetailScreenState extends State<CircleDetailScreen> {
  late final CommunityApi _api = context.read<CirclesProvider>().api;
  Circle? _circle;
  ApiException? _error;
  bool _busy = false;
  bool _showActivities = false;

  List<Post>? _posts;
  List<Activity>? _activities;
  String? _safetyNotice;
  String? _listError;

  @override
  void initState() {
    super.initState();
    _circle = widget.preview;
    _load();
  }

  Future<void> _load() async {
    try {
      final c = await _api.circle(widget.id);
      if (!mounted) return;
      setState(() {
        _circle = c;
        _error = null;
      });
      if (c.isMember) _loadLists();
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e);
    }
  }

  Future<void> _loadLists() async {
    setState(() => _listError = null);
    try {
      final results = await Future.wait([_api.posts(widget.id), _api.activities(widget.id)]);
      if (!mounted) return;
      final activities = results[1] as Paged<Activity>;
      setState(() {
        _posts = (results[0] as Paged<Post>).items;
        _activities = activities.items;
        _safetyNotice = activities.extra['safety_notice'] as String?;
      });
    } on ApiException catch (e) {
      if (mounted) setState(() => _listError = e.message);
    }
  }

  Future<void> _run(Future<void> Function() call, {String? done}) async {
    setState(() => _busy = true);
    try {
      await call();
      if (done != null && mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(done)));
      await _load();
    } on ApiException catch (e) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.message)));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _leave(Circle c) async {
    final ok = await confirmDialog(context, title: 'Leave ${c.name}?', body: "You can join again any time.", confirm: 'Leave');
    if (!ok) return;
    await _run(() => _api.leave(c.id), done: 'You left ${c.name}.');
    if (mounted) setState(() => _posts = _activities = null);
  }

  Future<void> _closeCircle(Circle c) async {
    final ok = await confirmDialog(
      context,
      title: 'Close ${c.name}?',
      body: "This can't be undone. The circle becomes read only, disappears from Discover, and its activities are cancelled.",
      confirm: 'Close circle',
    );
    if (ok) await _run(() => _api.close(c.id), done: '${c.name} is closed.');
  }

  Future<void> _open(Widget screen) async {
    await Navigator.of(context).push(MaterialPageRoute(builder: (_) => MobileFrame(child: screen)));
    if (mounted) _load();
  }

  Future<void> _react(Post post, Reaction r) async {
    final on = !post.myReactions.contains(r);
    void put(Post p) => setState(() => _posts = [for (final x in _posts!) x.id == p.id ? p : x]);
    put(post.withReaction(r, on));
    try {
      await _api.react(post.id, r, on);
    } on ApiException catch (e) {
      put(post);
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.message)));
    }
  }

  Future<void> _options(Post post) async {
    final action = await showContentOptions(context, api: _api, target: ReportTarget.post, id: post.id, author: post.author, viewerIsCreator: _circle?.isCreator ?? false);
    if (action == ContentAction.hidden || action == ContentAction.deleted) {
      setState(() => _posts = _posts?.where((p) => p.id != post.id).toList());
    } else if (action == ContentAction.blocked || action == ContentAction.removedMember) {
      _loadLists();
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = _circle;
    final banned = context.watch<CirclesProvider>().me.data?.ban != null;
    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: Stack(
          children: [
            RefreshIndicator(
              color: AppColors.progressActive,
              onRefresh: _load,
              child: ListView(
                physics: const AlwaysScrollableScrollPhysics(),
                padding: const EdgeInsets.fromLTRB(24, 8, 24, 110),
                children: cascade([
                  Row(
                    children: [
                      IconButton(onPressed: () => Navigator.of(context).maybePop(), icon: const Icon(Icons.chevron_left, color: AppColors.textDark)),
                      const Spacer(),
                      if (c != null && c.isMember && c.isOpen && !banned)
                        IconButton(
                          tooltip: 'New post',
                          onPressed: () => _open(CreatePostScreen(initialCircle: c)),
                          icon: const Icon(Icons.add_circle_outline, color: AppColors.textDark),
                        ),
                      if (c != null) _menu(c),
                    ],
                  ),
                  if (c == null && _error != null)
                    _error!.statusCode == 404
                        ? const WellnessMessage(icon: Icons.visibility_off_outlined, title: 'Not available', body: "This circle isn't available any more.")
                        : WellnessError(message: _error!.message, sessionExpired: _error!.isSessionExpired, onRetry: _load)
                  else if (c == null)
                    const CircleDetailSkeleton()
                  else
                    ..._body(c),
                ]),
              ),
            ),
            const Positioned(right: 16, bottom: 24, child: SosButton()),
          ],
        ),
      ),
    );
  }

  Widget _menu(Circle c) {
    return PopupMenuButton<String>(
      tooltip: 'Circle options',
      icon: const Icon(Icons.more_horiz, color: AppColors.textDark),
      onSelected: (v) => switch (v) {
        'leave' => _leave(c),
        'close' => _closeCircle(c),
        _ => showReportSheet(context, api: _api, target: ReportTarget.community, id: c.id),
      },
      itemBuilder: (_) => [
        if (!c.isCreator) const PopupMenuItem(value: 'report', child: Text('Report circle')),
        if (c.isMember && !c.isCreator) const PopupMenuItem(value: 'leave', child: Text('Leave circle')),
        if (c.isCreator && c.isOpen) const PopupMenuItem(value: 'close', child: Text('Close circle')),
      ],
    );
  }

  List<Widget> _body(Circle c) {
    return [
      const SizedBox(height: 6),
      Container(
        height: 110,
        width: double.infinity,
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(22),
          gradient: LinearGradient(colors: c.topic.gradient, begin: Alignment.topLeft, end: Alignment.bottomRight),
        ),
        padding: const EdgeInsets.all(20),
        alignment: Alignment.bottomLeft,
        child: Text(c.name, style: AppTextStyles.heading(size: 26).copyWith(color: Colors.white)),
      ),
      const SizedBox(height: 10),
      Text(
        '${c.topic.label} · ${c.memberCount == 1 ? '1 member' : '${c.memberCount} members'} · run by ${c.creatorName}${c.creatorIsPsychologist ? ', psychologist' : ''}',
        style: AppTextStyles.body(size: 13),
      ),
      const SizedBox(height: 8),
      Text(c.description, style: AppTextStyles.body(color: AppColors.textDark)),
      if (c.psychologistsNotice.isNotEmpty) ...[
        const SizedBox(height: 14),
        SafetyNoticeBox(text: c.psychologistsNotice),
      ],
      if (!c.isOpen) ...[
        const SizedBox(height: 12),
        const WellnessMessage(icon: Icons.lock_outline, title: 'This circle is closed', body: 'You can still read it, but nothing new can be added.'),
      ],
      const SizedBox(height: 16),
      if (!c.isMember)
        SizedBox(
          width: double.infinity,
          height: 52,
          child: ElevatedButton(
            onPressed: _busy || !c.isOpen ? null : () => _run(() => _api.join(c.id), done: 'Welcome to ${c.name}.'),
            style: ElevatedButton.styleFrom(
              backgroundColor: AppColors.primaryDark,
              elevation: 0,
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
            ),
            child: _busy
                ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(color: Colors.white, strokeWidth: 2.2))
                : const Text('Join circle', style: TextStyle(color: Colors.white, fontWeight: FontWeight.w700)),
          ),
        )
      else ...[
        Row(
          children: [
            WellnessPill(label: 'Posts', selected: !_showActivities, onTap: () => setState(() => _showActivities = false)),
            const SizedBox(width: 8),
            WellnessPill(label: 'Activities', selected: _showActivities, onTap: () => setState(() => _showActivities = true)),
          ],
        ),
        const SizedBox(height: 14),
        if (_listError != null && _posts == null)
          WellnessError(message: _listError!, sessionExpired: false, onRetry: _loadLists)
        else if (_showActivities)
          ..._activityList(c)
        else
          ..._postList(),
      ],
    ];
  }

  List<Widget> _postList() {
    final posts = _posts;
    if (posts == null) return const [PostsSkeleton()];
    if (posts.isEmpty) return const [WellnessMessage(icon: Icons.forum_outlined, title: 'No posts yet', body: 'Be the first to share something.')];
    return [
      for (final post in posts)
        PostCard(
          post: post,
          showCircle: false,
          onTap: () => _open(PostDetailScreen(post: post, viewerIsCreator: _circle?.isCreator ?? false)),
          onReact: (r) => _react(post, r),
          onMoreTap: () => _options(post),
        ),
    ];
  }

  List<Widget> _activityList(Circle c) {
    final list = _activities;
    return [
      if (_safetyNotice != null) SafetyNoticeBox(text: _safetyNotice!),
      if (c.isCreator && c.isOpen)
        Padding(
          padding: const EdgeInsets.only(bottom: 12),
          child: OutlinedButton.icon(
            onPressed: () => _open(OrganiseActivityScreen(circle: c)),
            icon: const Icon(Icons.add, color: AppColors.textDark),
            label: const Text('Organise an activity', style: TextStyle(color: AppColors.textDark)),
            style: OutlinedButton.styleFrom(
              side: const BorderSide(color: AppColors.border),
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
              minimumSize: const Size.fromHeight(48),
            ),
          ),
        ),
      if (list == null)
        const ListSkeleton(count: 2, leading: 44, lines: 2)
      else if (list.isEmpty)
        const WellnessMessage(icon: Icons.event_outlined, title: 'No activities planned', body: 'When the creator plans a walk or coffee, it shows here.')
      else
        for (final a in list) ActivityRow(activity: a, onTap: () => _open(ActivityDetailScreen(id: a.id))),
    ];
  }
}

/// The backend's activity safety notice, always shown with activities.
class SafetyNoticeBox extends StatelessWidget {
  const SafetyNoticeBox({super.key, required this.text});
  final String text;

  @override
  Widget build(BuildContext context) {
    return Container(
      margin: const EdgeInsets.only(bottom: 12),
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(color: AppColors.infoBoxBackground, borderRadius: BorderRadius.circular(16)),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Icon(Icons.shield_outlined, size: 16, color: AppColors.infoBoxText),
          const SizedBox(width: 10),
          Expanded(child: Text(text, style: const TextStyle(fontSize: 12, color: AppColors.infoBoxText, height: 1.4))),
        ],
      ),
    );
  }
}

class ActivityRow extends StatelessWidget {
  const ActivityRow({super.key, required this.activity, required this.onTap});
  final Activity activity;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final a = activity;
    final status = a.isCancelled
        ? 'Cancelled'
        : a.signedUp
            ? "You're going"
            : a.isFull
                ? 'Full'
                : '${a.spots - a.spotsTaken} spots left';
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Material(
        color: Colors.white,
        borderRadius: BorderRadius.circular(20),
        child: InkWell(
          borderRadius: BorderRadius.circular(20),
          onTap: onTap,
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Row(
              children: [
                Container(
                  width: 44,
                  height: 44,
                  decoration: BoxDecoration(color: AppColors.chipUnselected, borderRadius: BorderRadius.circular(14)),
                  child: Icon(a.type.icon, color: AppColors.primaryDark, size: 20),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(a.title, style: const TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark)),
                      Text('${DateLabels.day(a.startsAt)}, ${DateLabels.time(a.startsAt)} · ${a.cityName}', style: AppTextStyles.body(size: 12)),
                      Text(status, style: AppTextStyles.body(size: 12, color: a.isCancelled ? AppColors.sos : AppColors.progressActive)),
                    ],
                  ),
                ),
                const Icon(Icons.chevron_right, color: AppColors.textMuted),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
