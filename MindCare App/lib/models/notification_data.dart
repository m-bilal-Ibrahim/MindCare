import 'package:flutter/material.dart';

import '../core/theme/app_colors.dart';
import '../core/utils/date_labels.dart';

class NotificationItem {
  const NotificationItem({
    required this.id,
    required this.icon,
    required this.iconBackground,
    required this.title,
    required this.subtitle,
    required this.timeAgo,
    required this.isToday,
    this.isRead = false,
    this.type = '',
    this.targetType = '',
    this.targetId,
  });

  /// e.g. community_comment, payment_received.
  final String type;

  final String id;
  final IconData icon;
  final Color iconBackground;
  final String title;
  final String subtitle;
  final String timeAgo;
  final bool isToday;
  final bool isRead;

  /// What a tap opens, e.g. community_post; '' when there's nothing to open.
  final String targetType;
  final int? targetId;

  NotificationItem copyWith({bool? isRead}) {
    return NotificationItem(
      id: id,
      icon: icon,
      iconBackground: iconBackground,
      title: title,
      subtitle: subtitle,
      timeAgo: timeAgo,
      isToday: isToday,
      isRead: isRead ?? this.isRead,
      type: type,
      targetType: targetType,
      targetId: targetId,
    );
  }

  /// From GET /notifications/; title and body are shown as sent.
  factory NotificationItem.fromJson(Map<String, dynamic> j, {DateTime? now}) {
    final created = DateTime.tryParse(j['created_at'] as String? ?? '')?.toLocal() ?? DateTime.now();
    final today = now ?? DateTime.now();
    final type = j['type'] as String? ?? '';
    final (IconData icon, Color bg) = switch (type) {
      _ when type.startsWith('community_') => (Icons.groups_outlined, AppColors.chipUnselected),
      _ when type.startsWith('session') => (Icons.calendar_today_outlined, AppColors.infoBoxBackground),
      _ when type.startsWith('care') => (Icons.favorite_border, AppColors.insightBoltBg),
      _ when type.startsWith('payment_') => (Icons.receipt_long_outlined, AppColors.insightSunBg),
      _ => (Icons.notifications_none, AppColors.insightSunBg),
    };
    return NotificationItem(
      id: '${j['id']}',
      icon: icon,
      iconBackground: bg,
      title: j['title'] as String? ?? '',
      subtitle: j['body'] as String? ?? '',
      timeAgo: DateLabels.ago(created),
      isToday: created.year == today.year && created.month == today.month && created.day == today.day,
      isRead: j['is_read'] as bool? ?? false,
      type: type,
      targetType: j['target_type'] as String? ?? '',
      targetId: j['target_id'] as int?,
    );
  }
}
