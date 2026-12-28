import 'dart:async';

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../models/breathing_data.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../main.dart';
import '../../models/wellness_data.dart';
import '../../providers/motivation_provider.dart' show Loadable;
import '../../providers/wellness_provider.dart';
import '../../widgets/motion/motion.dart';
import '../../widgets/wellness/wellness_widgets.dart';
import '../care/breathing_player_screen.dart';
import 'wellness_detail_screen.dart';

/// Wellness library: search, category chips, filters, cards with a heart.
/// With [savedOnly] it lists the patient's saved items instead.
class WellnessLibraryScreen extends StatefulWidget {
  const WellnessLibraryScreen({super.key, this.savedOnly = false, this.initialCategory});
  final bool savedOnly;

  /// Opens the library on one category (e.g. from an Aida suggestion).
  final WellnessCategory? initialCategory;

  @override
  State<WellnessLibraryScreen> createState() => _WellnessLibraryScreenState();
}

class _WellnessLibraryScreenState extends State<WellnessLibraryScreen> {
  final _search = TextEditingController();
  final _scroll = ScrollController();
  Timer? _debounce;

  static const _durations = [5, 10, 20, 30];

  @override
  void initState() {
    super.initState();
    final p = context.read<WellnessProvider>();
    _search.text = p.filters.search;
    _scroll.addListener(() {
      if (!widget.savedOnly && _scroll.position.extentAfter < 300) context.read<WellnessProvider>().loadMoreLibrary();
    });
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      final p = context.read<WellnessProvider>();
      if (widget.savedOnly) {
        p.loadSaved();
      } else if (widget.initialCategory != null) {
        p.loadLibrary(WellnessFilters(category: widget.initialCategory));
      } else {
        p.ensureLibrary();
      }
    });
  }

  @override
  void dispose() {
    _debounce?.cancel();
    _search.dispose();
    _scroll.dispose();
    super.dispose();
  }

  void _apply(WellnessFilters f) => context.read<WellnessProvider>().loadLibrary(f);

  WellnessFilters _with({
    Object? category = _keep,
    Object? kind = _keep,
    Object? difficulty = _keep,
    Object? maxDuration = _keep,
    String? search,
  }) {
    final f = context.read<WellnessProvider>().filters;
    return WellnessFilters(
      category: identical(category, _keep) ? f.category : category as WellnessCategory?,
      kind: identical(kind, _keep) ? f.kind : kind as WellnessKind?,
      difficulty: identical(difficulty, _keep) ? f.difficulty : difficulty as Difficulty?,
      maxDuration: identical(maxDuration, _keep) ? f.maxDuration : maxDuration as int?,
      search: search ?? f.search,
    );
  }

  void _onSearch(String text) {
    _debounce?.cancel();
    _debounce = Timer(const Duration(milliseconds: 400), () {
      if (mounted) _apply(_with(search: text));
    });
  }

  Future<void> _toggle(WellnessItem item) async {
    final error = await context.read<WellnessProvider>().toggleFavourite(item);
    if (error != null && mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(error)));
  }

  void _open(WellnessItem item) => Navigator.of(context).push(
        MaterialPageRoute(builder: (_) => MobileFrame(child: WellnessDetailScreen(id: item.id, preview: item))),
      );

  Future<void> _openFilters() async {
    final p = context.read<WellnessProvider>();
    var kind = p.filters.kind;
    var difficulty = p.filters.difficulty;
    var maxDuration = p.filters.maxDuration;
    final apply = await showModalBottomSheet<bool>(
      context: context,
      backgroundColor: AppColors.background,
      shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(24))),
      builder: (sheet) => StatefulBuilder(
        builder: (sheet, setSheet) {
          Widget group<T>(String label, List<T> values, T? selected, String Function(T) name, ValueChanged<T?> onPick) => Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(label, style: AppTextStyles.label()),
                  const SizedBox(height: 10),
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: [
                      WellnessPill(label: 'Any', selected: selected == null, onTap: () => setSheet(() => onPick(null))),
                      for (final v in values) WellnessPill(label: name(v), selected: selected == v, onTap: () => setSheet(() => onPick(v))),
                    ],
                  ),
                  const SizedBox(height: 20),
                ],
              );
          return SafeArea(
            child: Padding(
              padding: const EdgeInsets.fromLTRB(24, 20, 24, 16),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('Filters', style: AppTextStyles.heading(size: 24)),
                  const SizedBox(height: 18),
                  group<WellnessKind>('TYPE', WellnessKind.values, kind, (k) => k.label, (v) => kind = v),
                  group<int>('HOW LONG', _durations, maxDuration, (d) => 'Up to $d min', (v) => maxDuration = v),
                  group<Difficulty>('EFFORT', Difficulty.values, difficulty, (d) => d.label, (v) => difficulty = v),
                  SizedBox(
                    width: double.infinity,
                    height: 52,
                    child: ElevatedButton(
                      onPressed: () => Navigator.pop(sheet, true),
                      style: ElevatedButton.styleFrom(
                        backgroundColor: AppColors.primaryDark,
                        elevation: 0,
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
                      ),
                      child: const Text('Show results', style: TextStyle(color: Colors.white, fontWeight: FontWeight.w700)),
                    ),
                  ),
                ],
              ),
            ),
          );
        },
      ),
    );
    if (apply == true && mounted) _apply(_with(kind: kind, difficulty: difficulty, maxDuration: maxDuration));
  }

  @override
  Widget build(BuildContext context) {
    final p = context.watch<WellnessProvider>();
    final state = widget.savedOnly ? p.saved : p.library;
    final f = p.filters;
    final extraFilters = [f.kind, f.difficulty, f.maxDuration].where((v) => v != null).length;

    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: RefreshIndicator(
          color: AppColors.progressActive,
          onRefresh: () => widget.savedOnly ? p.loadSaved() : p.loadLibrary(),
          child: ListView(
            controller: _scroll,
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.fromLTRB(24, 8, 24, 32),
            children: [
              Row(
                children: [
                  IconButton(
                    onPressed: () => Navigator.of(context).maybePop(),
                    icon: const Icon(Icons.chevron_left, color: AppColors.textDark),
                  ),
                  Expanded(
                    child: Text(
                      widget.savedOnly ? 'SAVED' : 'WELLNESS',
                      textAlign: TextAlign.center,
                      style: const TextStyle(letterSpacing: 1, color: AppColors.textLabel, fontWeight: FontWeight.w600, fontSize: 12),
                    ),
                  ),
                  if (widget.savedOnly)
                    const SizedBox(width: 48)
                  else
                    IconButton(
                      tooltip: 'Saved',
                      onPressed: () => Navigator.of(context).push(
                        MaterialPageRoute(builder: (_) => const MobileFrame(child: WellnessLibraryScreen(savedOnly: true))),
                      ),
                      icon: const Icon(Icons.favorite_border, color: AppColors.textDark),
                    ),
                ],
              ),
              const SizedBox(height: 8),
              Reveal(
                child: WellnessBand(
                  title: widget.savedOnly ? 'What you kept.' : 'Small things that help.',
                  subtitle: widget.savedOnly ? 'Only you can see what you save.' : 'Reading, breathing and gentle routines.',
                  saved: widget.savedOnly,
                ),
              ),
              if (!widget.savedOnly) ...[
                const SizedBox(height: 18),
                Row(
                  children: [
                    Expanded(
                      child: TextField(
                        controller: _search,
                        maxLength: 120,
                        onChanged: _onSearch,
                        textInputAction: TextInputAction.search,
                        decoration: InputDecoration(
                          counterText: '',
                          hintText: 'Search',
                          hintStyle: AppTextStyles.body(size: 15, color: AppColors.textLabel),
                          prefixIcon: const Icon(Icons.search, color: AppColors.textMuted),
                          filled: true,
                          fillColor: Colors.white,
                          contentPadding: const EdgeInsets.symmetric(vertical: 14),
                          border: OutlineInputBorder(borderRadius: BorderRadius.circular(14), borderSide: const BorderSide(color: AppColors.border)),
                          enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(14), borderSide: const BorderSide(color: AppColors.border)),
                          focusedBorder: OutlineInputBorder(
                            borderRadius: BorderRadius.circular(14),
                            borderSide: const BorderSide(color: AppColors.progressActive, width: 1.4),
                          ),
                        ),
                      ),
                    ),
                    const SizedBox(width: 10),
                    Material(
                      color: extraFilters > 0 ? AppColors.chipSelected : Colors.white,
                      borderRadius: BorderRadius.circular(14),
                      child: InkWell(
                        borderRadius: BorderRadius.circular(14),
                        onTap: _openFilters,
                        child: SizedBox(
                          width: 50,
                          height: 50,
                          child: Stack(
                            alignment: Alignment.center,
                            children: [
                              Icon(Icons.tune, color: extraFilters > 0 ? Colors.white : AppColors.textDark),
                              if (extraFilters > 0)
                                Positioned(
                                  top: 6,
                                  right: 6,
                                  child: Text('$extraFilters', style: const TextStyle(color: Colors.white, fontSize: 10, fontWeight: FontWeight.w700)),
                                ),
                            ],
                          ),
                        ),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 14),
                SingleChildScrollView(
                  scrollDirection: Axis.horizontal,
                  clipBehavior: Clip.none, // room for the pills' hover lift
                  child: Row(
                    children: [
                      WellnessPill(label: 'All', selected: f.category == null, onTap: () => _apply(_with(category: null))),
                      for (final c in WellnessCategory.values) ...[
                        const SizedBox(width: 8),
                        WellnessPill(
                          label: c.label,
                          icon: wellnessCategoryIcon(c),
                          color: wellnessColor(c),
                          selected: f.category == c,
                          onTap: () => _apply(_with(category: c)),
                        ),
                      ],
                    ],
                  ),
                ),
              ],
              const SizedBox(height: 18),
              ..._results(p, state),
            ],
          ),
        ),
      ),
    );
  }

  List<Widget> _results(WellnessProvider p, Loadable<List<WellnessItem>> state) {
    final items = state.data;
    if (items == null && state.error != null) {
      return [
        WellnessError(
          message: state.error!,
          sessionExpired: state.sessionExpired,
          onRetry: widget.savedOnly ? p.loadSaved : p.loadLibrary,
        ),
      ];
    }
    if (items == null || state.loading && items.isEmpty) return const [WellnessListSkeleton()];
    if (items.isEmpty) {
      if (widget.savedOnly) {
        return const [
          WellnessMessage(icon: Icons.favorite_border, title: 'Nothing saved yet', body: 'Tap the heart on anything in the library to keep it here.'),
        ];
      }
      return [
        if (p.libraryEmpty) ...[
          const WellnessMessage(
            icon: Icons.spa_outlined,
            title: 'The library is being prepared',
            body: 'Our clinical team is reviewing the first articles and practices. Check back soon.',
          ),
          const SizedBox(height: 22),
          Text('TRY NOW', style: AppTextStyles.label()),
          const SizedBox(height: 12),
          // Built into the app, so there is always something here.
          for (final (i, pattern) in const [BreathingPattern.quickBreath, BreathingPattern.boxBreathing].indexed)
            Reveal(index: i + 1, child: _BreathingCard(pattern: pattern)),
        ] else
          WellnessMessage(
            icon: Icons.search_off,
            title: 'Nothing matches',
            body: 'Try fewer filters or a different word.',
            actionLabel: 'Clear filters',
            onAction: () {
              _search.clear();
              _apply(const WellnessFilters());
            },
          ),
      ];
    }
    return [
      for (final (i, item) in items.indexed)
        Reveal(
          key: ValueKey(item.id), // a new filter result cascades in again
          index: i < 6 ? i : 0,
          child: Padding(
            padding: const EdgeInsets.only(bottom: 12),
            child: WellnessCard(item: item, saved: p.isFavourite(item), onTap: () => _open(item), onFavourite: () => _toggle(item)),
          ),
        ),
      if (!widget.savedOnly && p.loadingMore) const WellnessListSkeleton(count: 1),
      if (!widget.savedOnly && p.disclaimer != null)
        Padding(
          padding: const EdgeInsets.only(top: 8),
          child: Text(p.disclaimer!, textAlign: TextAlign.center, style: AppTextStyles.body(size: 11, color: AppColors.textLabel)),
        ),
    ];
  }
}

/// One of the app's own breathing exercises.
class _BreathingCard extends StatelessWidget {
  const _BreathingCard({required this.pattern});
  final BreathingPattern pattern;

  @override
  Widget build(BuildContext context) {
    final color = wellnessColor(WellnessCategory.stressReduction);
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: PressScale(
        tint: color,
        onTap: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => MobileFrame(child: BreathingPlayerScreen(pattern: pattern)))),
        child: Container(
          padding: const EdgeInsets.all(16),
          decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(20)),
          child: Row(
            children: [
              BreathingGlow(
                color: color,
                child: Container(
                  width: 48,
                  height: 48,
                  decoration: BoxDecoration(color: color, shape: BoxShape.circle),
                  child: const Icon(Icons.air, color: Colors.white),
                ),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(pattern.title, style: const TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark, fontSize: 15)),
                    const SizedBox(height: 3),
                    Text(pattern.subtitle, style: AppTextStyles.body(size: 13)),
                  ],
                ),
              ),
              Icon(Icons.play_circle_fill, color: color, size: 30),
            ],
          ),
        ),
      ),
    );
  }
}

const _keep = Object();
