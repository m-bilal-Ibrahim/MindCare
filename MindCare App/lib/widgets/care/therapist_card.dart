import 'package:cached_network_image/cached_network_image.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/constants/features.dart';
import '../../core/theme/app_colors.dart';
import '../../models/therapy_data.dart';
import '../../providers/therapy_provider.dart';
import '../motion/motion.dart';

/// The psychologist's photo, or their initials.
class TherapistAvatar extends StatelessWidget {
  const TherapistAvatar({super.key, required this.therapist, this.radius = 26});
  final Therapist therapist;
  final double radius;

  @override
  Widget build(BuildContext context) {
    final photo = therapist.photoUrl;
    return CircleAvatar(
      radius: radius,
      backgroundColor: therapist.avatarColor,
      backgroundImage: photo == null ? null : CachedNetworkImageProvider(photo),
      child: photo == null ? Text(therapist.initials, style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w700)) : null,
    );
  }
}

/// Bookmark: keeps the psychologist under Saved psychologists.
class SaveTherapistButton extends StatelessWidget {
  const SaveTherapistButton({super.key, required this.therapist});
  final Therapist therapist;

  Future<void> _toggle(BuildContext context) async {
    final therapy = context.read<TherapyProvider>();
    final messenger = ScaffoldMessenger.of(context)..hideCurrentSnackBar();
    final ok = await therapy.toggleBookmark(therapist.id);
    final text = !ok
        ? "That couldn't be saved. Please try again."
        : therapy.isBookmarked(therapist.id)
            ? '${therapist.name} is saved. Find them in Care or Me.'
            : '${therapist.name} is no longer saved.';
    messenger.showSnackBar(SnackBar(content: Text(text)));
  }

  @override
  Widget build(BuildContext context) {
    final saved = context.select<TherapyProvider, bool>((t) => t.isBookmarked(therapist.id));
    return IconButton(
      tooltip: saved ? 'Remove from saved' : 'Save psychologist',
      onPressed: () => _toggle(context),
      icon: AnimatedSwitcher(
        duration: const Duration(milliseconds: 220),
        transitionBuilder: (child, a) => ScaleTransition(scale: a, child: child),
        child: Icon(saved ? Icons.bookmark : Icons.bookmark_border, key: ValueKey(saved), color: saved ? AppColors.progressActive : AppColors.textDark),
      ),
    );
  }
}

class TherapistCard extends StatelessWidget {
  const TherapistCard({super.key, required this.therapist, required this.onViewPlan});
  final Therapist therapist;
  final VoidCallback onViewPlan;

  @override
  Widget build(BuildContext context) {
    final details = [
      if (therapist.yearsExperience != null) '${therapist.yearsExperience} yrs',
      if (therapist.languages.isNotEmpty) therapist.languages,
    ].join('  ·  ');

    return Padding(
      padding: const EdgeInsets.only(bottom: 14),
      child: PressScale(
        child: Container(
          padding: const EdgeInsets.all(18),
          decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(20)),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  TherapistAvatar(therapist: therapist),
                  const SizedBox(width: 14),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(therapist.name, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 16, color: AppColors.textDark)),
                        const SizedBox(height: 2),
                        Text(therapist.specialty, style: const TextStyle(fontSize: 13, color: AppColors.textMuted)),
                        const SizedBox(height: 4),
                        Text(details, style: const TextStyle(fontSize: 12, color: AppColors.textMuted)),
                        if (Features.ratings) const SizedBox(height: 2),
                        if (Features.ratings) const Row(
                          children: [
                            Icon(Icons.star_border, size: 13, color: AppColors.textMuted),
                            SizedBox(width: 3),
                            Flexible(child: Text('Ratings not available yet', style: TextStyle(fontSize: 12, color: AppColors.textMuted))),
                          ],
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(width: 8),
                  Column(
                    crossAxisAlignment: CrossAxisAlignment.end,
                    children: [
                      Text(therapist.feeText, style: const TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark)),
                      const Text('/ session', style: TextStyle(fontSize: 11, color: AppColors.textMuted)),
                    ],
                  ),
                ],
              ),
              const SizedBox(height: 14),
              Row(
                children: [
                  Expanded(
                    child: Align(
                      alignment: Alignment.centerLeft,
                      child: _Tag(
                        label: therapist.accepting ? 'Open' : 'Not taking patients',
                        bg: therapist.accepting ? const Color(0xFFFFE3AC) : const Color(0xFFF0DBD3),
                        dotColor: therapist.accepting ? AppColors.progressActive : AppColors.sos,
                      ),
                    ),
                  ),
                  SaveTherapistButton(therapist: therapist),
                  ElevatedButton(
                    onPressed: onViewPlan,
                    style: ElevatedButton.styleFrom(
                      backgroundColor: AppColors.progressActive,
                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                      padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 10),
                    ),
                    child: const Text('View plan', style: TextStyle(color: Colors.white, fontWeight: FontWeight.w600, fontSize: 13)),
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

class _Tag extends StatelessWidget {
  const _Tag({required this.label, required this.bg, required this.dotColor});
  final String label;
  final Color bg;
  final Color dotColor;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(20)),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Container(width: 6, height: 6, decoration: BoxDecoration(color: dotColor, shape: BoxShape.circle)),
          const SizedBox(width: 5),
          Flexible(child: Text(label, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w600, color: AppColors.textDark))),
        ],
      ),
    );
  }
}
