import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';
import '../../core/utils/date_labels.dart';
import '../../models/community_data.dart';
import '../motion/motion.dart';

/// One post: author (nickname or real name, exactly as sent), circle, text,
/// heart / hug toggles and the comment count.
class PostCard extends StatelessWidget {
  const PostCard({super.key, required this.post, this.onMoreTap, this.onTap, this.onReact, this.showCircle = true});
  final Post post;
  final VoidCallback? onMoreTap;
  final VoidCallback? onTap;
  final void Function(Reaction reaction)? onReact;
  final bool showCircle;

  @override
  Widget build(BuildContext context) {
    final a = post.author;
    return Padding(
      padding: const EdgeInsets.only(bottom: 14),
      child: PressScale(
        onTap: onTap,
        child: Container(
          padding: const EdgeInsets.all(18),
          decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(20)),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  AuthorAvatar(author: a),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        AuthorName(author: a),
                        Text.rich(
                          TextSpan(
                            style: const TextStyle(color: AppColors.textMuted, fontSize: 12),
                            children: [
                              if (showCircle) ...[
                                const TextSpan(text: 'in '),
                                TextSpan(
                                  text: post.circleName,
                                  style: const TextStyle(color: AppColors.progressActive, fontWeight: FontWeight.w600),
                                ),
                                if (post.createdAt != null) const TextSpan(text: ' · '),
                              ],
                              if (post.createdAt != null) TextSpan(text: DateLabels.ago(post.createdAt!)),
                            ],
                          ),
                          overflow: TextOverflow.ellipsis,
                        ),
                      ],
                    ),
                  ),
                  if (onMoreTap != null)
                    IconButton(
                      tooltip: 'Post options',
                      onPressed: onMoreTap,
                      visualDensity: VisualDensity.compact,
                      icon: const Icon(Icons.more_horiz, color: AppColors.textMuted, size: 18),
                    ),
                ],
              ),
              const SizedBox(height: 12),
              Text(post.body, style: const TextStyle(color: AppColors.textDark, fontSize: 14, height: 1.4)),
              const SizedBox(height: 10),
              Row(
                children: [
                  _ReactionButton(
                    icon: Icons.favorite_border,
                    activeIcon: Icons.favorite,
                    label: 'Heart',
                    count: post.hearts,
                    active: post.myReactions.contains(Reaction.heart),
                    onTap: onReact == null ? null : () => onReact!(Reaction.heart),
                  ),
                  const SizedBox(width: 6),
                  _ReactionButton(
                    icon: Icons.volunteer_activism_outlined,
                    activeIcon: Icons.volunteer_activism,
                    label: 'Hug',
                    count: post.hugs,
                    active: post.myReactions.contains(Reaction.hug),
                    onTap: onReact == null ? null : () => onReact!(Reaction.hug),
                  ),
                  const SizedBox(width: 6),
                  Semantics(
                    label: '${post.commentCount} comments',
                    child: Padding(
                      padding: const EdgeInsets.all(8),
                      child: Row(
                        children: [
                          const Icon(Icons.chat_bubble_outline, size: 16, color: AppColors.textMuted),
                          const SizedBox(width: 5),
                          Text('${post.commentCount}', style: const TextStyle(fontSize: 13, color: AppColors.textMuted)),
                        ],
                      ),
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class AuthorAvatar extends StatelessWidget {
  const AuthorAvatar({super.key, required this.author, this.radius = 18});
  final Author author;
  final double radius;

  @override
  Widget build(BuildContext context) {
    final name = author.name.trim();
    return CircleAvatar(
      radius: radius,
      backgroundColor: author.isAnonymous ? AppColors.textLabel : AppColors.progressActive,
      child: author.isAnonymous
          ? Icon(Icons.person_outline, color: Colors.white, size: radius)
          : Text(
              name.isEmpty ? '?' : name[0].toUpperCase(),
              style: TextStyle(color: Colors.white, fontWeight: FontWeight.w700, fontSize: radius * 0.75),
            ),
    );
  }
}

/// Name, "Creator" badge only when the author runs the circle, and "You".
class AuthorName extends StatelessWidget {
  const AuthorName({super.key, required this.author});
  final Author author;

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        Flexible(
          child: Text(
            author.name,
            overflow: TextOverflow.ellipsis,
            style: const TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark, fontSize: 14),
          ),
        ),
        if (author.isPsychologist) const _Badge('Psychologist', AppColors.accentWarm),
        if (author.isCreator) const _Badge('Creator', AppColors.chipSelected),
        if (author.isMine) const _Badge('You', AppColors.textLabel),
      ],
    );
  }
}

class _Badge extends StatelessWidget {
  const _Badge(this.text, this.color);
  final String text;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return Container(
      margin: const EdgeInsets.only(left: 6),
      padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 2),
      decoration: BoxDecoration(color: color.withValues(alpha: 0.14), borderRadius: BorderRadius.circular(8)),
      child: Text(
        text,
        style: TextStyle(fontSize: 10, fontWeight: FontWeight.w700, color: color),
      ),
    );
  }
}

class _ReactionButton extends StatelessWidget {
  const _ReactionButton({required this.icon, required this.activeIcon, required this.label, required this.count, required this.active, this.onTap});
  final IconData icon;
  final IconData activeIcon;
  final String label;
  final int count;
  final bool active;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final color = active ? AppColors.sos : AppColors.textMuted;
    return Semantics(
      button: true,
      toggled: active,
      label: '$label, $count',
      excludeSemantics: true,
      child: InkWell(
        borderRadius: BorderRadius.circular(16),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.all(8),
          child: Row(
            children: [
              Icon(active ? activeIcon : icon, size: 16, color: color),
              const SizedBox(width: 5),
              Text('$count', style: TextStyle(fontSize: 13, color: color)),
            ],
          ),
        ),
      ),
    );
  }
}
