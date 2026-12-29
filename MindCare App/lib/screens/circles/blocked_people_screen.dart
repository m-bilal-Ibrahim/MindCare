import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../widgets/common/skeleton.dart';
import '../../widgets/common/page_skeletons.dart';
import '../../widgets/motion/motion.dart';
import '../../core/services/api_client.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../models/community_data.dart';
import '../../providers/circles_provider.dart';
import '../../widgets/circles/circle_tag_card.dart';
import '../../widgets/profile/profile_widgets.dart';
import '../../widgets/wellness/wellness_widgets.dart' show WellnessError, WellnessMessage;

class BlockedPeopleScreen extends StatefulWidget {
  const BlockedPeopleScreen({super.key});

  @override
  State<BlockedPeopleScreen> createState() => _BlockedPeopleScreenState();
}

class _BlockedPeopleScreenState extends State<BlockedPeopleScreen> {
  List<BlockedPerson>? _people;
  ApiException? _error;
  final Set<int> _busy = {};

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final list = await context.read<CirclesProvider>().api.blocks();
      if (mounted) setState(() => _people = list);
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e);
    }
  }

  Future<void> _unblock(BlockedPerson b) async {
    setState(() => _busy.add(b.id));
    try {
      await context.read<CirclesProvider>().api.unblock(b.id);
      if (!mounted) return;
      setState(() => _people = _people!.where((p) => p.id != b.id).toList());
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('${b.name} is unblocked.')));
    } on ApiException catch (e) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.message)));
    } finally {
      if (mounted) setState(() => _busy.remove(b.id));
    }
  }

  @override
  Widget build(BuildContext context) {
    final people = _people;
    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(24, 8, 24, 32),
          children: cascade([
            const ProfileTopBar(label: 'BLOCKED PEOPLE'),
            const SizedBox(height: 8),
            Text("People you've blocked.", style: AppTextStyles.heading(size: 26)),
            const SizedBox(height: 6),
            Text("You don't see their posts or comments. They aren't told.", style: AppTextStyles.body()),
            const SizedBox(height: 20),
            if (people == null && _error != null)
              WellnessError(message: _error!.message, sessionExpired: _error!.isSessionExpired, onRetry: _load)
            else if (people == null)
              const ListSkeleton(count: 3, leading: 0, gap: 10, radius: 18, trailing: SkeletonBox(width: 62, height: 14, radius: 7))
            else if (people.isEmpty)
              const WellnessMessage(icon: Icons.block, title: 'Nobody blocked', body: 'Use the menu on a post or comment to block someone.')
            else
              for (final b in people)
                Container(
                  margin: const EdgeInsets.only(bottom: 10),
                  padding: const EdgeInsets.fromLTRB(16, 12, 8, 12),
                  decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(18)),
                  child: Row(
                    children: [
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(b.name, style: const TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark)),
                            if (b.circleName != null) Text('in ${b.circleName}', style: AppTextStyles.body(size: 12)),
                          ],
                        ),
                      ),
                      TextButton(
                        onPressed: _busy.contains(b.id) ? null : () => _unblock(b),
                        child: const Text('Unblock', style: TextStyle(color: AppColors.textDark, fontWeight: FontWeight.w600)),
                      ),
                    ],
                  ),
                ),
          ]),
        ),
      ),
    );
  }
}
