import 'package:flutter/material.dart';
import '../../core/utils/app_feedback.dart';
import 'package:cached_network_image/cached_network_image.dart';
import 'package:provider/provider.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/services/api_client.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../main.dart';
import '../../models/wellness_data.dart';
import '../../providers/wellness_provider.dart';
import '../../widgets/common/skeleton.dart';
import '../../widgets/motion/motion.dart';
import '../../widgets/motivation/recitation_player.dart';
import '../../widgets/wellness/wellness_widgets.dart';
import '../care/breathing_player_screen.dart';

/// One library item: cover, meta, safety note, steps, body, audio, video,
/// breathing player and the disclaimer. Opened by id so a care-plan task can
/// link here too.
class WellnessDetailScreen extends StatefulWidget {
  const WellnessDetailScreen({super.key, required this.id, this.preview});
  final int id;

  /// The card the patient tapped, shown in the header while the rest loads.
  final WellnessItem? preview;

  @override
  State<WellnessDetailScreen> createState() => _WellnessDetailScreenState();
}

class _WellnessDetailScreenState extends State<WellnessDetailScreen> {
  WellnessDetail? _detail;
  ApiException? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    if (_error != null) setState(() => _error = null);
    try {
      final d = await context.read<WellnessProvider>().item(widget.id);
      if (mounted) setState(() => _detail = d);
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e);
    }
  }

  Future<void> _toggle(WellnessItem item) async {
    final error = await context.read<WellnessProvider>().toggleFavourite(item);
    if (error != null && mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(error)));
  }

  Future<void> _openVideo(String url) async {
    final ok = await launchUrl(Uri.parse(url), mode: LaunchMode.externalApplication);
    if (!ok && mounted) ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text("Couldn't open the video.")));
  }

  @override
  Widget build(BuildContext context) {
    final p = context.watch<WellnessProvider>();
    final d = _detail;
    final item = d?.item ?? widget.preview;

    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(24, 8, 24, 32),
          children: [
            Row(
              children: [
                IconButton(
                  onPressed: () => Navigator.of(context).maybePop(),
                  icon: const Icon(Icons.chevron_left, color: AppColors.textDark),
                ),
                const Spacer(),
                if (item != null) FavouriteButton(saved: p.isFavourite(item), onTap: () => _toggle(item), size: 24),
              ],
            ),
            const SizedBox(height: 8),
            if (_error != null && d == null)
              _error!.statusCode == 404
                  ? const WellnessMessage(
                      icon: Icons.visibility_off_outlined,
                      title: 'Not available',
                      body: 'This resource is no longer available.',
                    )
                  : WellnessError(message: _error!.message, sessionExpired: _error!.isSessionExpired, onRetry: _load)
            else if (d == null)
              const WellnessDetailSkeleton()
            else
              ...cascade(_content(d), step: 45),
          ],
        ),
      ),
    );
  }

  List<Widget> _content(WellnessDetail d) {
    final item = d.item;
    final color = wellnessColor(item.category);
    return [
      if (item.imageUrl != null)
        ClipRRect(
          borderRadius: BorderRadius.circular(22),
          child: AspectRatio(
            aspectRatio: 16 / 9,
            child: CachedNetworkImage(
              imageUrl: item.imageUrl!,
              fit: BoxFit.cover,
              placeholder: (_, __) => const Shimmer(child: SkeletonBox(height: double.infinity, radius: 0)),
              errorWidget: (_, __, ___) => Container(color: color.withValues(alpha: 0.16)),
            ),
          ),
        )
      else
        Align(
          alignment: Alignment.centerLeft,
          child: BreathingGlow(
            color: color,
            child: WellnessCover(item: item, size: 88, radius: 44),
          ),
        ),
      const SizedBox(height: 18),
      Text(
        (item.category?.label ?? '').toUpperCase(),
        style: TextStyle(fontSize: 11, letterSpacing: 1, fontWeight: FontWeight.w700, color: color),
      ),
      const SizedBox(height: 6),
      Text(item.title, style: AppTextStyles.heading(size: 28)),
      const SizedBox(height: 6),
      Text(wellnessMeta(item), style: AppTextStyles.body(size: 13, color: AppColors.textLabel)),
      if (item.summary.isNotEmpty) ...[
        const SizedBox(height: 12),
        Text(item.summary, style: AppTextStyles.body()),
      ],
      if (d.safetyNote != null) ...[
        const SizedBox(height: 18),
        Container(
          padding: const EdgeInsets.all(14),
          decoration: BoxDecoration(color: AppColors.insightBoltBg, borderRadius: BorderRadius.circular(16)),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Icon(Icons.health_and_safety_outlined, size: 18, color: AppColors.textDark),
              const SizedBox(width: 10),
              Expanded(child: Text(d.safetyNote!, style: AppTextStyles.body(size: 13, color: AppColors.textDark))),
            ],
          ),
        ),
      ],
      if (d.breathing != null) ...[
        const SizedBox(height: 18),
        _ActionTile(
          icon: Icons.air,
          color: color,
          title: 'Start breathing',
          subtitle: d.breathing!.subtitle,
          onTap: () => Navigator.of(context).push(
            MaterialPageRoute(builder: (_) => MobileFrame(child: BreathingPlayerScreen(pattern: d.breathing!))),
          ),
        ),
      ],
      if (d.audioUrl != null) ...[
        const SizedBox(height: 18),
        Container(
          padding: const EdgeInsets.all(14),
          decoration: BoxDecoration(color: AppColors.primaryDark, borderRadius: BorderRadius.circular(22)),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Padding(
                padding: EdgeInsets.fromLTRB(4, 0, 4, 10),
                child: Text('LISTEN', style: TextStyle(color: Colors.white70, letterSpacing: 1, fontSize: 11, fontWeight: FontWeight.w700)),
              ),
              // The signed link expires in minutes, so fetch a fresh one before playing.
              RecitationPlayer(fetchUrl: () async => (await context.read<WellnessProvider>().item(item.id)).audioUrl),
            ],
          ),
        ),
      ],
      if (d.videoUrl != null) ...[
        const SizedBox(height: 12),
        _ActionTile(
          icon: Icons.play_circle_outline,
          color: color,
          title: 'Watch the video',
          subtitle: 'Opens outside MindCare',
          trailing: Icons.open_in_new,
          onTap: () => _openVideo(d.videoUrl!),
        ),
      ],
      if (d.steps.isNotEmpty) ...[
        const SizedBox(height: 24),
        Text('STEPS', style: AppTextStyles.label()),
        const SizedBox(height: 12),
        for (final (i, step) in d.steps.indexed)
          Padding(
            padding: const EdgeInsets.only(bottom: 12),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Container(
                  width: 26,
                  height: 26,
                  alignment: Alignment.center,
                  decoration: BoxDecoration(color: color, shape: BoxShape.circle),
                  child: Text('${i + 1}', style: const TextStyle(color: Colors.white,fontWeight: FontWeight.w700, fontSize: 12)),
                ),
                const SizedBox(width: 12),
                Expanded(child: Text(step, style: AppTextStyles.body(color: AppColors.textDark))),
              ],
            ),
          ),
      ],
      if (d.body.trim().isNotEmpty) ...[
        const SizedBox(height: 20),
        Text(d.body, style: AppTextStyles.body(color: AppColors.textDark).copyWith(height: 1.6)),
      ],
      if (d.source != null) ...[
        const SizedBox(height: 16),
        Text('Source: ${d.source}', style: AppTextStyles.body(size: 12, color: AppColors.textLabel)),
      ],
      if (item.kind?.name != 'article') ...[
        const SizedBox(height: 24),
        OutlinedButton.icon(
          icon: const Icon(Icons.check),
          label: const Text('I did this'),
          onPressed: () => runAction(context, () => ApiClient.instance.post('/rewards/me/wellness/${item.id}/done/', const {}), success: 'Nice work. Saved to your progress.'),
        ),
      ],
      if (d.disclaimer.isNotEmpty) ...[
        const SizedBox(height: 24),
        Container(
          padding: const EdgeInsets.all(14),
          decoration: BoxDecoration(color: AppColors.infoBoxBackground, borderRadius: BorderRadius.circular(16)),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Icon(Icons.info_outline, size: 18, color: AppColors.infoBoxText),
              const SizedBox(width: 10),
              Expanded(child: Text(d.disclaimer, style: const TextStyle(fontSize: 12, color: AppColors.infoBoxText, height: 1.4))),
            ],
          ),
        ),
      ],
    ];
  }
}

class _ActionTile extends StatelessWidget {
  const _ActionTile({
    required this.icon,
    required this.color,
    required this.title,
    required this.subtitle,
    required this.onTap,
    this.trailing = Icons.chevron_right,
  });
  final IconData icon;
  final Color color;
  final String title;
  final String subtitle;
  final VoidCallback onTap;
  final IconData trailing;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      button: true,
      child: PressScale(
        onTap: onTap,
        radius: 18,
        tint: color,
        child: Container(
          padding: const EdgeInsets.all(14),
          decoration: BoxDecoration(color: Color.lerp(Colors.white, color, 0.09), borderRadius: BorderRadius.circular(18)),
          child: Row(
            children: [
              Container(
                width: 40,
                height: 40,
                decoration: BoxDecoration(color: color, borderRadius: BorderRadius.circular(12)),
                child: Icon(icon, color: Colors.white, size: 20),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(title, style: const TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark)),
                    Text(subtitle, style: AppTextStyles.body(size: 12)),
                  ],
                ),
              ),
              Icon(trailing, size: 18, color: AppColors.textMuted),
            ],
          ),
        ),
      ),
    );
  }
}
