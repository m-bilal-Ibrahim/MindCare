import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';
import '../../core/theme/app_colors.dart';
import '../../core/utils/app_feedback.dart';
import '../../providers/therapy_provider.dart';
import '../../widgets/common/sos_button.dart';

/// The call happens in the psychologist's video link (Meet / Zoom).
class InSessionScreen extends StatelessWidget {
  const InSessionScreen({super.key, required this.session});
  final Map<String, dynamic> session;

  Future<void> _open(BuildContext context) async {
    final link = session['video_link'] as String?;
    if (link == null) return showMessage(context, 'The video link appears here once your psychologist adds it.');
    if (!await launchUrl(Uri.parse(link), mode: LaunchMode.externalApplication) && context.mounted) showMessage(context, "Couldn't open the video link: $link");
  }

  void _sheet(BuildContext context, String title, String text) {
    showModalBottomSheet(
      context: context,
      backgroundColor: const Color(0xFF241611),
      shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(24))),
      builder: (_) => SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(title, style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w700, fontSize: 16)),
              const SizedBox(height: 12),
              Text(text, style: const TextStyle(color: Colors.white60, fontSize: 14)),
            ],
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final name = (session['psychologist'] as Map<String, dynamic>)['full_name'] as String;
    void controls() => showMessage(context, 'Use the controls in your video app.');

    return Scaffold(
      backgroundColor: const Color(0xFF241611),
      body: SafeArea(
        child: Container(
          decoration: const BoxDecoration(
            gradient: RadialGradient(center: Alignment(0, -0.2), radius: 1.2, colors: [Color(0xFF5A3A24), Color(0xFF241611)]),
          ),
          child: Stack(
            children: [
              Positioned(
                top: 16,
                left: 16,
                child: Container(
                  padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                  decoration: BoxDecoration(color: Colors.black.withValues(alpha: 0.35), borderRadius: BorderRadius.circular(20)),
                  child: Text(
                    'MEET · ${sessionTimeLabel(session['starts_at'] as String)}',
                    style: const TextStyle(color: Colors.white, fontSize: 11, fontWeight: FontWeight.w700),
                  ),
                ),
              ),
              Center(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Container(width: 130, height: 130, decoration: BoxDecoration(color: Colors.white.withValues(alpha: 0.12), shape: BoxShape.circle)),
                    const SizedBox(height: 34),
                    Text(name, style: const TextStyle(color: Colors.white, fontSize: 26, fontFamily: 'serif')),
                    const SizedBox(height: 6),
                    Text(
                      session['video_link'] == null ? 'No video link yet.' : 'The call opens in your video app.',
                      style: const TextStyle(color: Colors.white60, fontSize: 14),
                    ),
                    const SizedBox(height: 18),
                    FilledButton.icon(
                      style: FilledButton.styleFrom(backgroundColor: AppColors.progressActive),
                      onPressed: () => _open(context),
                      icon: const Icon(Icons.videocam_outlined, size: 18),
                      label: const Text('Open video call'),
                    ),
                  ],
                ),
              ),
              Positioned(
                left: 16,
                right: 16,
                bottom: 24,
                child: Row(
                  mainAxisAlignment: MainAxisAlignment.spaceEvenly,
                  children: [
                    _ControlButton(icon: Icons.mic_none, onTap: controls),
                    _ControlButton(icon: Icons.videocam_outlined, onTap: controls),
                    _ControlButton(icon: Icons.chat_bubble_outline, onTap: () => _sheet(context, 'In-call chat', 'Not available yet.')),
                    _ControlButton(icon: Icons.more_horiz, onTap: () => _sheet(context, 'Captions and issue reports', 'Not available yet.')),
                    _ControlButton(icon: Icons.call_end, color: const Color(0xFFD8664B), onTap: () => Navigator.of(context).maybePop()),
                  ],
                ),
              ),
              const Positioned(right: 16, bottom: 100, child: SosButton()),
            ],
          ),
        ),
      ),
    );
  }
}

class _ControlButton extends StatelessWidget {
  const _ControlButton({required this.icon, required this.onTap, this.color});
  final IconData icon;
  final VoidCallback onTap;
  final Color? color;

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        width: 52,
        height: 52,
        decoration: BoxDecoration(color: color ?? Colors.white.withValues(alpha: 0.15), shape: BoxShape.circle),
        child: Icon(icon, color: Colors.white, size: 20),
      ),
    );
  }
}
