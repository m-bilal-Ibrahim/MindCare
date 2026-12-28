import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../widgets/motion/motion.dart';
import '../../widgets/motion/page_band.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../providers/account_provider.dart';
import '../../widgets/common/async_view.dart';
import '../../widgets/common/page_skeletons.dart';

class PastSessionsScreen extends StatelessWidget {
  const PastSessionsScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return AsyncView<void>(
      page: true,
      title: 'PAST SESSIONS',
      skeleton: const ListSkeleton(heading: true),
      load: () => context.read<AccountProvider>().loadPastSessions(),
      builder: (context, _, __) => _buildBody(context),
    );
  }

  Widget _buildBody(BuildContext context) {
    final provider = context.watch<AccountProvider>();

    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(24, 8, 24, 30),
          children: cascade([
            Row(
              children: [
                IconButton(
                  onPressed: () => Navigator.of(context).maybePop(),
                  icon: const Icon(Icons.chevron_left, color: AppColors.textDark),
                ),
                const Expanded(
                  child: Text(
                    'PAST SESSIONS',
                    textAlign: TextAlign.center,
                    style: TextStyle(letterSpacing: 1, color: AppColors.textLabel, fontWeight: FontWeight.w600, fontSize: 12),
                  ),
                ),
                const SizedBox(width: 48),
              ],
            ),
            const SizedBox(height: 8),
            PageBand(
              title: 'Your sessions & notes.',
              subtitle: provider.pastSessions.isEmpty
                  ? 'No sessions on record yet.'
                  : '${provider.pastSessions.length} ${provider.pastSessions.length == 1 ? 'session' : 'sessions'} on record.',
              colors: BandColors.schedule,
              icons: const [Icons.history, Icons.sticky_note_2_outlined],
            ),
            const SizedBox(height: 20),
            if (provider.pastSessions.isEmpty)
              Container(
                padding: const EdgeInsets.all(18),
                decoration: BoxDecoration(color: AppColors.cardBackground, borderRadius: BorderRadius.circular(18)),
                child: Row(
                  children: [
                    const Icon(Icons.history, size: 20, color: AppColors.textMuted),
                    const SizedBox(width: 12),
                    Expanded(
                      child: Text(
                        'After each session, its date and any notes your therapist shares will appear here.',
                        style: AppTextStyles.body(size: 13),
                      ),
                    ),
                  ],
                ),
              ),
            ...provider.pastSessions.map((session) {
              return Container(
                margin: const EdgeInsets.only(bottom: 12),
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(20)),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Container(
                          width: 38,
                          height: 38,
                          decoration: BoxDecoration(color: const Color(0xFFDCEAE2), borderRadius: BorderRadius.circular(11)),
                          child: const Icon(Icons.terrain, size: 17, color: AppColors.textDark),
                        ),
                        const SizedBox(width: 12),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(session.therapistName, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14, color: AppColors.textDark)),
                              Text('${session.date} · ${session.durationMinutes} min', style: const TextStyle(fontSize: 12, color: AppColors.textMuted)),
                            ],
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 12),
                    Text(session.summary, style: const TextStyle(fontSize: 13, color: AppColors.textDark, height: 1.4)),
                    const SizedBox(height: 10),
                    Row(
                      children: [
                        const Icon(Icons.notes, size: 14, color: AppColors.textMuted),
                        const SizedBox(width: 6),
                        const Text(
                          'Session notes: not available yet',
                          style: TextStyle(fontSize: 11, color: AppColors.textMuted, fontWeight: FontWeight.w600),
                        ),
                      ],
                    ),
                  ],
                ),
              );
            }),
          ]),
        ),
      ),
    );
  }
}