// Wellness library (6.9): articles, guided practices and routines.

import 'breathing_data.dart';

enum WellnessKind {
  article('article', 'Read'),
  practice('practice', 'Practice'),
  routine('routine', 'Routine');

  const WellnessKind(this.api, this.label);
  final String api;
  final String label;

  static WellnessKind? fromApi(String? v) => values.where((k) => k.api == v).firstOrNull;
}

enum WellnessCategory {
  stressReduction('stress_reduction', 'Stress'),
  mindfulness('mindfulness', 'Mindfulness'),
  relaxation('relaxation', 'Relaxation'),
  sleep('sleep', 'Sleep'),
  exercise('exercise', 'Exercise'),
  yoga('yoga', 'Yoga'),
  nutrition('nutrition', 'Nutrition');

  const WellnessCategory(this.api, this.label);
  final String api;
  final String label;

  static WellnessCategory? fromApi(String? v) => values.where((c) => c.api == v).firstOrNull;
}

enum Difficulty {
  gentle('gentle', 'Gentle'),
  moderate('moderate', 'Moderate'),
  demanding('demanding', 'Demanding');

  const Difficulty(this.api, this.label);
  final String api;
  final String label;

  static Difficulty? fromApi(String? v) => values.where((d) => d.api == v).firstOrNull;
}

/// A library card (list and favourites).
class WellnessItem {
  const WellnessItem({
    required this.id,
    required this.kind,
    required this.category,
    required this.title,
    required this.summary,
    required this.durationMinutes,
    required this.difficulty,
    this.imageUrl,
    this.hasAudio = false,
    this.isFavourite = false,
  });

  final int id;
  final WellnessKind? kind;
  final WellnessCategory? category;
  final String title;
  final String summary;
  final int durationMinutes;
  final Difficulty? difficulty;

  /// Signed link valid for a few minutes; never cache it.
  final String? imageUrl;
  final bool hasAudio;
  final bool isFavourite;

  WellnessItem copyWith({bool? isFavourite}) => WellnessItem(
        id: id,
        kind: kind,
        category: category,
        title: title,
        summary: summary,
        durationMinutes: durationMinutes,
        difficulty: difficulty,
        imageUrl: imageUrl,
        hasAudio: hasAudio,
        isFavourite: isFavourite ?? this.isFavourite,
      );

  factory WellnessItem.fromJson(Map<String, dynamic> j) => WellnessItem(
        id: j['id'] as int,
        kind: WellnessKind.fromApi(j['kind'] as String?),
        category: WellnessCategory.fromApi(j['category'] as String?),
        title: j['title'] as String? ?? '',
        summary: j['summary'] as String? ?? '',
        durationMinutes: j['duration_minutes'] as int? ?? 0,
        difficulty: Difficulty.fromApi(j['difficulty'] as String?),
        imageUrl: j['image_url'] as String?,
        hasAudio: j['has_audio'] as bool? ?? false,
        // null for psychologists
        isFavourite: j['is_favourite'] as bool? ?? false,
      );
}

/// The full item (GET items/{id}/).
class WellnessDetail {
  const WellnessDetail({
    required this.item,
    required this.body,
    required this.steps,
    required this.disclaimer,
    this.safetyNote,
    this.source,
    this.videoUrl,
    this.audioUrl,
    this.breathing,
  });

  final WellnessItem item;
  final String body;
  final List<String> steps;
  final String disclaimer;
  final String? safetyNote;
  final String? source;
  final String? videoUrl;
  final String? audioUrl;

  /// Practices only: feeds the existing breathing player.
  final BreathingPattern? breathing;

  factory WellnessDetail.fromJson(Map<String, dynamic> j) {
    final item = WellnessItem.fromJson(j);
    final b = j['breathing'] as Map<String, dynamic>?;
    String? text(String key) {
      final v = j[key] as String?;
      return v == null || v.trim().isEmpty ? null : v;
    }

    return WellnessDetail(
      item: item,
      body: j['body'] as String? ?? '',
      steps: (j['steps'] as List? ?? const []).map((s) => s.toString()).toList(),
      disclaimer: j['disclaimer'] as String? ?? '',
      safetyNote: text('safety_note'),
      source: text('source'),
      videoUrl: text('video_url'),
      audioUrl: text('audio_url'),
      breathing: b == null
          ? null
          : BreathingPattern(
              title: item.title,
              subtitle: '${b['breath_in_seconds']} in · ${b['breath_hold_seconds']} hold · '
                  '${b['breath_out_seconds']} out · ${b['breath_hold_after_out_seconds']} hold',
              totalSeconds: (item.durationMinutes > 0 ? item.durationMinutes : 3) * 60,
              inhale: b['breath_in_seconds'] as int? ?? 0,
              hold1: b['breath_hold_seconds'] as int? ?? 0,
              exhale: b['breath_out_seconds'] as int? ?? 0,
              hold2: b['breath_hold_after_out_seconds'] as int? ?? 0,
            ),
    );
  }
}

class WellnessPage {
  const WellnessPage({required this.items, required this.hasMore, this.disclaimer});
  final List<WellnessItem> items;
  final bool hasMore;
  final String? disclaimer;
}

/// Library filters; null means "any".
class WellnessFilters {
  const WellnessFilters({this.category, this.kind, this.difficulty, this.maxDuration, this.search = ''});

  final WellnessCategory? category;
  final WellnessKind? kind;
  final Difficulty? difficulty;
  final int? maxDuration;
  final String search;

  bool get isEmpty => category == null && kind == null && difficulty == null && maxDuration == null && search.trim().isEmpty;

  Map<String, String> toQuery() => {
        if (category != null) 'category': category!.api,
        if (kind != null) 'kind': kind!.api,
        if (difficulty != null) 'difficulty': difficulty!.api,
        if (maxDuration != null) 'max_duration': '$maxDuration',
        if (search.trim().isNotEmpty) 'search': search.trim(),
      };
}
