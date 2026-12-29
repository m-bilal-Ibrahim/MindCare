import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../widgets/common/page_skeletons.dart';
import '../../widgets/motion/motion.dart';
import '../../core/services/api_client.dart';
import '../../core/services/community_api.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/date_labels.dart';
import '../../core/utils/validators.dart';
import '../../models/community_data.dart';
import '../../providers/circles_provider.dart';
import '../../widgets/circles/circle_tag_card.dart';
import '../../widgets/circles/post_card.dart';
import '../../widgets/circles/post_options_sheet.dart';
import '../../widgets/wellness/wellness_widgets.dart' show WellnessError, WellnessMessage;
import 'create_post_screen.dart' show AnonymousSwitch, messageError;

/// A post with its comments (oldest first) and a reply box.
/// Opened from a card ([post]) or from a notification ([postId]).
class PostDetailScreen extends StatefulWidget {
  const PostDetailScreen({super.key, this.post, this.postId, this.viewerIsCreator = false}) : assert(post != null || postId != null);
  final Post? post;
  final int? postId;
  final bool viewerIsCreator;

  @override
  State<PostDetailScreen> createState() => _PostDetailScreenState();
}

class _PostDetailScreenState extends State<PostDetailScreen> {
  late final CommunityApi _api = context.read<CirclesProvider>().api;
  final _reply = TextEditingController();
  Post? _post;
  ApiException? _error;
  List<Comment>? _comments;
  bool _anonymous = true;
  bool _sending = false;
  String? _replyError;

  int get _id => widget.post?.id ?? widget.postId!;

  @override
  void initState() {
    super.initState();
    _post = widget.post;
    _load();
  }

  @override
  void dispose() {
    _reply.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    try {
      final results = await Future.wait([_api.post(_id), _api.comments(_id)]);
      if (!mounted) return;
      setState(() {
        _post = results[0] as Post;
        _comments = (results[1] as Paged<Comment>).items;
        _error = null;
      });
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e);
    }
  }

  void _update(Post p) {
    setState(() => _post = p);
    context.read<CirclesProvider>().replacePost(p);
  }

  Future<void> _react(Reaction r) async {
    final post = _post!;
    final on = !post.myReactions.contains(r);
    _update(post.withReaction(r, on));
    try {
      await _api.react(post.id, r, on);
    } on ApiException catch (e) {
      _update(post);
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.message)));
    }
  }

  Future<void> _send() async {
    final error = messageError(_reply.text, label: 'Comment', max: 1000);
    if (error != null) return setState(() => _replyError = error);
    setState(() {
      _sending = true;
      _replyError = null;
    });
    try {
      final c = await _api.addComment(_id, body: Validators.normalizeMultiline(_reply.text), anonymous: _anonymous);
      if (!mounted) return;
      _reply.clear();
      setState(() => _comments = [...?_comments, c]);
      _update(_post!.withCommentCount(_post!.commentCount + 1));
    } on ApiException catch (e) {
      if (mounted) setState(() => _replyError = e.fieldErrors['body'] ?? e.fieldErrors['is_anonymous'] ?? e.message);
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  Future<void> _postOptions() async {
    final post = _post!;
    final action = await showContentOptions(
      context,
      api: _api,
      target: ReportTarget.post,
      id: post.id,
      author: post.author,
      viewerIsCreator: widget.viewerIsCreator,
    );
    if (!mounted) return;
    if (action == ContentAction.hidden || action == ContentAction.deleted || action == ContentAction.blocked) {
      context.read<CirclesProvider>().removePost(post.id);
      Navigator.of(context).maybePop();
    }
  }

  Future<void> _commentOptions(Comment c) async {
    final action = await showContentOptions(
      context,
      api: _api,
      target: ReportTarget.comment,
      id: c.id,
      author: c.author,
      viewerIsCreator: widget.viewerIsCreator,
    );
    if (action == ContentAction.deleted || action == ContentAction.blocked || action == ContentAction.removedMember) _load();
  }

  @override
  Widget build(BuildContext context) {
    final post = _post;
    final banned = context.watch<CirclesProvider>().me.data?.ban != null;
    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: Column(
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(24, 8, 24, 0),
              child: Row(
                children: [
                  IconButton(
                    onPressed: () => Navigator.of(context).maybePop(),
                    icon: const Icon(Icons.chevron_left, color: AppColors.textDark),
                  ),
                  Expanded(
                    child: Text(
                      post?.circleName.toUpperCase() ?? 'POST',
                      textAlign: TextAlign.center,
                      overflow: TextOverflow.ellipsis,
                      style: const TextStyle(letterSpacing: 1, color: AppColors.textLabel, fontWeight: FontWeight.w600, fontSize: 12),
                    ),
                  ),
                  const SizedBox(width: 48),
                ],
              ),
            ),
            Expanded(
              child: ListView(
                padding: const EdgeInsets.fromLTRB(24, 8, 24, 16),
                children: cascade([
                  if (post == null && _error != null)
                    _error!.statusCode == 404
                        ? const WellnessMessage(icon: Icons.visibility_off_outlined, title: 'Not available', body: "This post isn't available any more.")
                        : WellnessError(message: _error!.message, sessionExpired: _error!.isSessionExpired, onRetry: _load)
                  else if (post == null)
                    const PostsSkeleton(count: 1)
                  else ...[
                    PostCard(post: post, onReact: _react, onMoreTap: _postOptions),
                    Text('COMMENTS', style: AppTextStyles.label()),
                    const SizedBox(height: 10),
                    if (_comments == null)
                      const _CommentsSkeleton()
                    else if (_comments!.isEmpty)
                      Text('No comments yet. Say something kind.', style: AppTextStyles.body(size: 13))
                    else
                      for (final c in _comments!) _CommentTile(comment: c, onMore: () => _commentOptions(c)),
                  ],
                ]),
              ),
            ),
            if (post != null && !banned) _composer(),
          ],
        ),
      ),
    );
  }

  Widget _composer() {
    return Material(
      color: Colors.white,
      shape: const Border(top: BorderSide(color: AppColors.border)),
      child: Padding(
        padding: const EdgeInsets.fromLTRB(16, 8, 8, 8),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Row(
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                Expanded(
                  child: TextField(
                    controller: _reply,
                    minLines: 1,
                    maxLines: 4,
                    maxLength: 1000,
                    onChanged: (_) => _replyError == null ? null : setState(() => _replyError = null),
                    decoration: InputDecoration(
                      hintText: 'Write a comment',
                      border: InputBorder.none,
                      counterText: '',
                      errorText: _replyError,
                      errorMaxLines: 3,
                    ),
                  ),
                ),
                IconButton(
                  tooltip: 'Send',
                  onPressed: _sending ? null : _send,
                  icon: const Icon(Icons.send_rounded, color: AppColors.primaryDark),
                ),
              ],
            ),
            AnonymousSwitch(value: _anonymous, onChanged: (v) => setState(() => _anonymous = v), dense: true),
          ],
        ),
      ),
    );
  }
}

class _CommentTile extends StatelessWidget {
  const _CommentTile({required this.comment, required this.onMore});
  final Comment comment;
  final VoidCallback onMore;

  @override
  Widget build(BuildContext context) {
    return Container(
      margin: const EdgeInsets.only(bottom: 10),
      padding: const EdgeInsets.fromLTRB(14, 12, 4, 12),
      decoration: BoxDecoration(color: AppColors.cardBackground, borderRadius: BorderRadius.circular(16)),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          AuthorAvatar(author: comment.author, radius: 14),
          const SizedBox(width: 10),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                AuthorName(author: comment.author),
                if (comment.createdAt != null) Text(DateLabels.ago(comment.createdAt!), style: AppTextStyles.body(size: 11, color: AppColors.textLabel)),
                const SizedBox(height: 4),
                Text(comment.body, style: const TextStyle(color: AppColors.textDark, fontSize: 14, height: 1.4)),
              ],
            ),
          ),
          IconButton(
            tooltip: 'Comment options',
            visualDensity: VisualDensity.compact,
            onPressed: onMore,
            icon: const Icon(Icons.more_horiz, size: 18, color: AppColors.textMuted),
          ),
        ],
      ),
    );
  }
}


/// Comments: who wrote it and a line or two.
class _CommentsSkeleton extends StatelessWidget {
  const _CommentsSkeleton();

  @override
  Widget build(BuildContext context) => const ListSkeleton(count: 2, leading: 28, circle: true, lines: 2, gap: 10, radius: 16);
}
