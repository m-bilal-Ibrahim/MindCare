import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../widgets/settings/sensor_motion.dart';
import '../../widgets/motion/page_band.dart' show BandColors;
import '../../widgets/motion/drift_band.dart';
import '../../widgets/motion/motion.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../providers/settings_provider.dart';
import '../../widgets/common/primary_button.dart';

class WearablesScreen extends StatefulWidget {
  const WearablesScreen({super.key});

  @override
  State<WearablesScreen> createState() => _WearablesScreenState();
}

class _WearablesScreenState extends State<WearablesScreen> {
  bool _loading = false;

  @override
  Widget build(BuildContext context) {
    final provider = context.watch<SettingsProvider>();
    final device = provider.wearable;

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
                    'WEARABLES',
                    textAlign: TextAlign.center,
                    style: TextStyle(letterSpacing: 1, color: AppColors.textLabel, fontWeight: FontWeight.w600, fontSize: 12),
                  ),
                ),
                const SizedBox(width: 48),
              ],
            ),
            const SizedBox(height: 8),
            if (device == null)
              DriftBand(
                colors: BandColors.schedule,
                orbs: const [AppColors.accent, AppColors.accentWarm, AppColors.moodContent],
                padding: const EdgeInsets.fromLTRB(20, 18, 20, 16),
                child: Column(
                  children: [
                    RippleRings(
                      size: 170,
                      color: Colors.white,
                      child: FloatBob(
                        distance: 5,
                        child: Container(
                          width: 76,
                          height: 76,
                          decoration: BoxDecoration(
                            color: Colors.white.withValues(alpha: 0.2),
                            shape: BoxShape.circle,
                            border: Border.all(color: Colors.white.withValues(alpha: 0.6)),
                          ),
                          child: const Icon(Icons.watch_outlined, color: Colors.white, size: 34),
                        ),
                      ),
                    ),
                    Text('No device paired yet.', textAlign: TextAlign.center, style: AppTextStyles.heading(size: 24).copyWith(color: Colors.white)),
                    const SizedBox(height: 8),
                    Text(
                      'When you pair your MindCare sensor, its battery, sync status and readings will show here, and Pulse will update from it.',
                      textAlign: TextAlign.center,
                      style: AppTextStyles.body(size: 13, color: Colors.white.withValues(alpha: 0.9)),
                    ),
                    const SizedBox(height: 10),
                    const PulseLine(),
                  ],
                ),
              )
            else ...[
              Text('Your connected device.', style: AppTextStyles.heading(size: 26)),
              const SizedBox(height: 20),
              Container(
                padding: const EdgeInsets.all(20),
                decoration: BoxDecoration(
                  gradient: const LinearGradient(
                    colors: [Color(0xFF742605), Color(0xFF431303)],
                    begin: Alignment.topLeft,
                    end: Alignment.bottomRight,
                  ),
                  borderRadius: BorderRadius.circular(24),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Container(
                          width: 46,
                          height: 46,
                          decoration: BoxDecoration(color: Colors.white.withValues(alpha: 0.14), shape: BoxShape.circle),
                          child: const Icon(Icons.watch, color: Colors.white, size: 22),
                        ),
                        const SizedBox(width: 14),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                device.name,
                                style: const TextStyle(color: Colors.white, fontSize: 18, fontFamily: 'serif'),
                              ),
                              Text(device.model, style: const TextStyle(color: Colors.white54, fontSize: 12)),
                            ],
                          ),
                        ),
                        Container(
                          padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                          decoration: BoxDecoration(
                            color: device.connected ? Colors.white.withValues(alpha: 0.16) : Colors.white.withValues(alpha: 0.08),
                            borderRadius: BorderRadius.circular(20),
                          ),
                          child: Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              Container(
                                width: 6,
                                height: 6,
                                decoration: BoxDecoration(
                                  color: device.connected ? AppColors.progressActive : Colors.white38,
                                  shape: BoxShape.circle,
                                ),
                              ),
                              const SizedBox(width: 5),
                              Text(
                                device.connected ? 'Connected' : 'Disconnected',
                                style: const TextStyle(color: Colors.white, fontSize: 11, fontWeight: FontWeight.w600),
                              ),
                            ],
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 20),
                    Row(
                      children: [
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              const Text('BATTERY', style: TextStyle(color: Colors.white54, fontSize: 10, letterSpacing: 1)),
                              const SizedBox(height: 6),
                              Text(
                                '${device.batteryPercent}%',
                                style: const TextStyle(color: Colors.white, fontSize: 20, fontWeight: FontWeight.w600),
                              ),
                            ],
                          ),
                        ),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              const Text('LAST SYNCED', style: TextStyle(color: Colors.white54, fontSize: 10, letterSpacing: 1)),
                              const SizedBox(height: 6),
                              Text(
                                device.lastSynced,
                                style: const TextStyle(color: Colors.white, fontSize: 14, fontWeight: FontWeight.w600),
                              ),
                            ],
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
            ],
            const SizedBox(height: 24),
            Text('WHAT IT SHARES', style: AppTextStyles.label()),
            const SizedBox(height: 12),
            Container(
              decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(20)),
              child: Column(
                children: const [
                  _DataRow(icon: BeatingHeart(color: AppColors.sos), color: AppColors.sos, label: 'Heart rate', about: 'How fast your heart beats'),
                  _DataRow(icon: FlowingAir(color: AppColors.accentWarm), color: AppColors.accentWarm, label: 'Breathing rate', about: 'Breaths in a minute'),
                  _DataRow(icon: WalkingSteps(color: AppColors.progressActive), color: AppColors.progressActive, label: 'Steps', about: 'How much you move', showDivider: false),
                ],
              ),
            ),
            if (device != null && device.connected) ...[
              const SizedBox(height: 26),
              PrimaryButton(
                label: 'Disconnect device',
                icon: null,
                loading: _loading,
                onPressed: () async {
                  setState(() => _loading = true);
                  await context.read<SettingsProvider>().disconnectWearable();
                  if (!mounted) return;
                  setState(() => _loading = false);
                },
              ),
            ],
          ]),
        ),
      ),
    );
  }
}

class _DataRow extends StatelessWidget {
  const _DataRow({required this.icon, required this.color, required this.label, required this.about, this.showDivider = true});
  final Widget icon;
  final Color color;
  final String label;
  final String about;
  final bool showDivider;

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        Padding(
          padding: const EdgeInsets.symmetric(vertical: 14, horizontal: 16),
          child: Row(
            children: [
              Container(
                width: 42,
                height: 42,
                alignment: Alignment.center,
                decoration: BoxDecoration(color: color.withValues(alpha: 0.13), shape: BoxShape.circle),
                child: icon,
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(label, style: const TextStyle(fontWeight: FontWeight.w600, color: AppColors.textDark, fontSize: 14)),
                    const SizedBox(height: 2),
                    Text(about, style: AppTextStyles.body(size: 12)),
                  ],
                ),
              ),
            ],
          ),
        ),
        if (showDivider) const Divider(height: 1, indent: 16, endIndent: 16, color: AppColors.border),
      ],
    );
  }
}
