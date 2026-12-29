// Community support (6.8): circles, posts, comments, activities, reports.
// Shapes follow MindCare Backend/docs/handoff/community.md.

import 'package:flutter/material.dart';

DateTime? _date(Object? v) => v is String ? DateTime.tryParse(v)?.toLocal() : null;

enum CircleTopic {
  anxiety('anxiety', 'Anxiety', [Color(0xFFD98B7A), Color(0xFFB85E4E)]),
  depression('depression', 'Depression', [Color(0xFFEE7224), Color(0xFFB2470A)]),
  stress('stress', 'Stress', [Color(0xFFE0A46B), Color(0xFFC97B4A)]),
  loneliness('loneliness', 'Loneliness', [Color(0xFFEF7627), Color(0xFFB94A0A)]),
  grief('grief', 'Grief', [Color(0xFFE1671C), Color(0xFFA84109)]),
  recovery('recovery', 'Recovery', [Color(0xFFEF7425), Color(0xFFA94109)]),
  newParents('new_parents', 'New parents', [Color(0xFFCBB36B), Color(0xFFA88E45)]),
  family('family', 'Family', [Color(0xFFDA9A8A), Color(0xFFB5705F)]),
  relationships('relationships', 'Relationships', [Color(0xFFF38733), Color(0xFFCA5612)]),
  workStudy('work_study', 'Work & study', [Color(0xFFF17E2C), Color(0xFFC3520F)]),
  faith('faith', 'Faith', [Color(0xFFD45E17), Color(0xFFA33E09)]),
  wins('wins', 'Wins', [Color(0xFFF3A428), Color(0xFFC97B12)]),
  other('other', 'Other', [Color(0xFF86624A), Color(0xFF7D5A45)]);

  const CircleTopic(this.api, this.label, this.gradient);
  final String api;
  final String label;
  final List<Color> gradient;

  static CircleTopic fromApi(String? v) => values.firstWhere((t) => t.api == v, orElse: () => other);
}

class Circle {
  const Circle({
    required this.id,
    required this.name,
    required this.description,
    required this.topic,
    required this.status,
    required this.creatorName,
    required this.memberCount,
    required this.isMember,
    required this.isCreator,
    this.creatorIsPsychologist = false,
    this.psychologistsNotice = '',
  });

  final int id;
  final String name;
  final String description;
  final CircleTopic topic;

  /// open, closed (read only) or removed.
  final String status;
  final String creatorName;
  final int memberCount;
  final bool isMember;
  final bool isCreator;
  final bool creatorIsPsychologist;

  /// Who can read this circle, in the server's words. Shown to members.
  final String psychologistsNotice;

  bool get isOpen => status == 'open';

  factory Circle.fromJson(Map<String, dynamic> j) => Circle(
        id: j['id'] as int,
        name: j['name'] as String? ?? '',
        description: j['description'] as String? ?? '',
        topic: CircleTopic.fromApi(j['topic'] as String?),
        status: j['status'] as String? ?? 'open',
        creatorName: j['creator_name'] as String? ?? '',
        memberCount: j['member_count'] as int? ?? 0,
        isMember: j['is_member'] as bool? ?? false,
        isCreator: j['is_creator'] as bool? ?? false,
        creatorIsPsychologist: j['creator_is_psychologist'] == true,
        psychologistsNotice: j['psychologists_notice'] as String? ?? '',
      );
}

class Author {
  const Author({required this.name, required this.isAnonymous, required this.isMine, required this.isCreator, this.isPsychologist = false});

  /// Shown exactly as sent: a nickname like "Member-4f2a9c", or a real name.
  final String name;
  final bool isAnonymous;
  final bool isMine;
  final bool isCreator;

  /// A verified psychologist; [name] is then their real name.
  final bool isPsychologist;

  factory Author.fromJson(Map<String, dynamic>? j) => Author(
        name: j?['name'] as String? ?? '',
        isAnonymous: j?['is_anonymous'] as bool? ?? true,
        isMine: j?['is_mine'] as bool? ?? false,
        isCreator: j?['is_creator'] as bool? ?? false,
        isPsychologist: j?['is_psychologist'] == true,
      );
}

enum Reaction {
  heart('heart'),
  hug('hug');

  const Reaction(this.api);
  final String api;
}

class Post {
  const Post({
    required this.id,
    required this.circleId,
    required this.circleName,
    required this.body,
    required this.author,
    required this.commentCount,
    required this.hearts,
    required this.hugs,
    required this.myReactions,
    this.createdAt,
  });

  final int id;
  final int circleId;
  final String circleName;
  final String body;
  final Author author;
  final int commentCount;
  final int hearts;
  final int hugs;
  final Set<Reaction> myReactions;
  final DateTime? createdAt;

  int count(Reaction r) => r == Reaction.heart ? hearts : hugs;

  Post _copy({int? hearts, int? hugs, Set<Reaction>? myReactions, int? commentCount}) => Post(
        id: id,
        circleId: circleId,
        circleName: circleName,
        body: body,
        author: author,
        commentCount: commentCount ?? this.commentCount,
        hearts: hearts ?? this.hearts,
        hugs: hugs ?? this.hugs,
        myReactions: myReactions ?? this.myReactions,
        createdAt: createdAt,
      );

  Post withReaction(Reaction r, bool on) {
    if (myReactions.contains(r) == on) return this;
    final delta = on ? 1 : -1;
    return _copy(
      hearts: hearts + (r == Reaction.heart ? delta : 0),
      hugs: hugs + (r == Reaction.hug ? delta : 0),
      myReactions: on ? {...myReactions, r} : ({...myReactions}..remove(r)),
    );
  }

  Post withCommentCount(int n) => _copy(commentCount: n);

  factory Post.fromJson(Map<String, dynamic> j) {
    final community = j['community'] as Map<String, dynamic>? ?? const {};
    final reactions = j['reactions'] as Map<String, dynamic>? ?? const {};
    final mine = (j['my_reactions'] as List? ?? const []).map((e) => e.toString()).toSet();
    return Post(
      id: j['id'] as int,
      circleId: community['id'] as int? ?? 0,
      circleName: community['name'] as String? ?? '',
      body: j['body'] as String? ?? '',
      author: Author.fromJson(j['author'] as Map<String, dynamic>?),
      commentCount: j['comment_count'] as int? ?? 0,
      hearts: reactions['heart'] as int? ?? 0,
      hugs: reactions['hug'] as int? ?? 0,
      myReactions: {for (final r in Reaction.values) if (mine.contains(r.api)) r},
      createdAt: _date(j['created_at']),
    );
  }
}

class Comment {
  const Comment({required this.id, required this.postId, required this.body, required this.author, this.createdAt});
  final int id;
  final int postId;
  final String body;
  final Author author;
  final DateTime? createdAt;

  factory Comment.fromJson(Map<String, dynamic> j) => Comment(
        id: j['id'] as int,
        postId: j['post'] as int? ?? 0,
        body: j['body'] as String? ?? '',
        author: Author.fromJson(j['author'] as Map<String, dynamic>?),
        createdAt: _date(j['created_at']),
      );
}

enum ActivityType {
  walk('walk', 'Walk', Icons.directions_walk),
  coffee('coffee', 'Coffee', Icons.local_cafe_outlined),
  meal('meal', 'Meal', Icons.restaurant_outlined),
  hike('hike', 'Hike', Icons.terrain_outlined),
  other('other', 'Other', Icons.groups_outlined);

  const ActivityType(this.api, this.label, this.icon);
  final String api;
  final String label;
  final IconData icon;

  static ActivityType fromApi(String? v) => values.firstWhere((t) => t.api == v, orElse: () => other);
}

class Activity {
  const Activity({
    required this.id,
    required this.circleId,
    required this.type,
    required this.title,
    required this.description,
    required this.cityName,
    required this.startsAt,
    required this.spots,
    required this.spotsTaken,
    required this.signedUp,
    required this.isOrganiser,
    required this.status,
    this.meetingPlace,
    this.publicNames,
    this.privateCount,
    this.psychologistName,
  });

  final int id;
  final int circleId;
  final ActivityType type;
  final String title;
  final String description;

  /// Only when you organise it or have signed up.
  final String? meetingPlace;
  final String cityName;
  final DateTime startsAt;
  final int spots;
  final int spotsTaken;
  final bool signedUp;
  final bool isOrganiser;

  /// scheduled or cancelled.
  final String status;

  /// Organiser, detail only.
  final List<String>? publicNames;
  final int? privateCount;

  /// Set when a verified psychologist organises it.
  final String? psychologistName;

  bool get isCancelled => status == 'cancelled';
  bool get isFull => spotsTaken >= spots;

  factory Activity.fromJson(Map<String, dynamic> j) {
    final attendees = j['attendees'] as Map<String, dynamic>?;
    final city = j['city'];
    return Activity(
      id: j['id'] as int,
      circleId: j['community'] as int? ?? 0,
      type: ActivityType.fromApi(j['activity_type'] as String?),
      psychologistName: j['organiser_is_psychologist'] == true ? j['organiser_name'] as String? : null,
      title: j['title'] as String? ?? '',
      description: j['description'] as String? ?? '',
      meetingPlace: j['meeting_place'] as String?,
      cityName: city is Map<String, dynamic> ? city['name'] as String? ?? '' : '',
      startsAt: _date(j['starts_at']) ?? DateTime.now(),
      spots: j['spots'] as int? ?? 0,
      spotsTaken: j['spots_taken'] as int? ?? 0,
      signedUp: j['signed_up'] as bool? ?? false,
      isOrganiser: j['is_organiser'] as bool? ?? false,
      status: j['status'] as String? ?? 'scheduled',
      publicNames: attendees == null ? null : (attendees['public_names'] as List? ?? const []).map((e) => e.toString()).toList(),
      privateCount: attendees?['private_count'] as int?,
    );
  }
}

class CreatorApplication {
  const CreatorApplication({required this.id, required this.status, this.reviewReason, this.createdAt});
  final int id;

  /// pending, approved, rejected or revoked.
  final String status;
  final String? reviewReason;
  final DateTime? createdAt;

  factory CreatorApplication.fromJson(Map<String, dynamic> j) {
    final reason = (j['review_reason'] as String?)?.trim();
    return CreatorApplication(
      id: j['id'] as int,
      status: j['status'] as String? ?? 'pending',
      reviewReason: reason == null || reason.isEmpty ? null : reason,
      createdAt: _date(j['created_at']),
    );
  }
}

class CommunityBan {
  const CommunityBan({required this.endsAt, required this.reason, required this.message});
  final DateTime? endsAt;
  final String reason;
  final String message;

  factory CommunityBan.fromJson(Map<String, dynamic> j) => CommunityBan(
        endsAt: _date(j['ends_at']),
        reason: j['reason'] as String? ?? '',
        message: j['message'] as String? ?? '',
      );
}

/// GET communities/me/
class CommunityMe {
  const CommunityMe({
    this.application,
    required this.canApply,
    this.canApplyFrom,
    required this.canCreate,
    required this.openCommunities,
    required this.maxOpenCommunities,
    required this.isProfilePublic,
    this.ban,
  });

  final CreatorApplication? application;
  final bool canApply;
  final DateTime? canApplyFrom;
  final bool canCreate;
  final int openCommunities;
  final int maxOpenCommunities;
  final bool isProfilePublic;
  final CommunityBan? ban;

  factory CommunityMe.fromJson(Map<String, dynamic> j) => CommunityMe(
        application: j['application'] is Map<String, dynamic> ? CreatorApplication.fromJson(j['application'] as Map<String, dynamic>) : null,
        canApply: j['can_apply'] as bool? ?? false,
        canApplyFrom: _date(j['can_apply_from']),
        canCreate: j['can_create'] as bool? ?? false,
        openCommunities: j['open_communities'] as int? ?? 0,
        maxOpenCommunities: j['max_open_communities'] as int? ?? 3,
        isProfilePublic: j['is_profile_public'] as bool? ?? false,
        ban: j['ban'] is Map<String, dynamic> ? CommunityBan.fromJson(j['ban'] as Map<String, dynamic>) : null,
      );
}

class BlockedPerson {
  const BlockedPerson({required this.id, required this.name, required this.isAnonymous, this.circleName});
  final int id;
  final String name;
  final bool isAnonymous;
  final String? circleName;

  factory BlockedPerson.fromJson(Map<String, dynamic> j) => BlockedPerson(
        id: j['id'] as int,
        name: j['name'] as String? ?? '',
        isAnonymous: j['is_anonymous'] as bool? ?? true,
        circleName: (j['community'] as Map<String, dynamic>?)?['name'] as String?,
      );
}

enum ReportReason {
  selfHarm('self_harm', 'Someone may hurt themselves'),
  threatsOrViolence('threats_or_violence', 'Threats or violence'),
  harassment('harassment', 'Harassment or bullying'),
  hateSpeech('hate_speech', 'Hate speech'),
  dangerousAdvice('dangerous_advice', 'Dangerous advice'),
  privacyBreach('privacy_breach', "Shares someone's private details"),
  spam('spam', 'Spam'),
  inappropriateContent('inappropriate_content', 'Inappropriate content'),
  other('other', 'Something else');

  const ReportReason(this.api, this.label);
  final String api;
  final String label;
}

enum ReportTarget { post, comment, activity, community }

class Helpline {
  const Helpline({required this.name, required this.number, this.description = ''});
  final String name;
  final String number;
  final String description;

  factory Helpline.fromJson(Map<String, dynamic> j) =>
      Helpline(name: j['name'] as String? ?? '', number: j['number'] as String? ?? '', description: j['description'] as String? ?? '');
}

/// The `safety` part of a self-harm report response.
class SafetyNotice {
  const SafetyNotice({required this.notice, required this.helplines});
  final String notice;
  final List<Helpline> helplines;

  factory SafetyNotice.fromJson(Map<String, dynamic> j) => SafetyNotice(
        notice: j['notice'] as String? ?? '',
        helplines: (j['helplines'] as List? ?? const []).whereType<Map<String, dynamic>>().map(Helpline.fromJson).toList(),
      );
}

class Paged<T> {
  const Paged({required this.items, required this.hasMore, this.extra = const {}});
  final List<T> items;
  final bool hasMore;

  /// Anything else on the page, e.g. activities' `safety_notice`.
  final Map<String, dynamic> extra;
}
