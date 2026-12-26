import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';
import '../motion/motion.dart';

/// Small helpers over a directory card (GET /psychologists/directory/).
extension PsychologistCard on Map<String, dynamic> {
  String get fullName => this['full_name'] as String? ?? '';

  String get initials {
    final parts = fullName.replaceFirst('Dr. ', '').trim().split(RegExp(r'\s+')).where((p) => p.isNotEmpty);
    return parts.take(2).map((p) => p[0].toUpperCase()).join();
  }

  String names(String key) => (this[key] as List? ?? const []).whereType<Map<String, dynamic>>().map((e) => e['name']).join(', ');

  String? get feeLabel => this['session_fee_pkr'] == null ? null : 'PKR ${this['session_fee_pkr']} / ${this['session_minutes']} min';
}

class PsychologistAvatar extends StatelessWidget {
  const PsychologistAvatar({super.key, required this.card, this.radius = 26});
  final Map<String, dynamic> card;
  final double radius;

  @override
  Widget build(BuildContext context) {
    final url = card['photo_url'] as String?;
    return CircleAvatar(
      radius: radius,
      backgroundColor: AppColors.progressActive,
      foregroundImage: url == null ? null : NetworkImage(url),
      child: Text(card.initials, style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w700)),
    );
  }
}

class TherapistCard extends StatelessWidget {
  const TherapistCard({super.key, required this.card, required this.onView});
  final Map<String, dynamic> card;
  final VoidCallback onView;

  @override
  Widget build(BuildContext context) {
    final open = card['is_accepting_patients'] == true;
    final years = card['years_of_experience'];
    return Padding(
      padding: const EdgeInsets.only(bottom: 14),
      child: PressScale(
        onTap: onView,
        child: Container(
          padding: const EdgeInsets.all(18),
          decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(20)),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              PsychologistAvatar(card: card),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(card.fullName, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 16, color: AppColors.textDark)),
                    const SizedBox(height: 2),
                    Text(card.names('specializations'), style: const TextStyle(fontSize: 13, color: AppColors.textMuted)),
                    const SizedBox(height: 4),
                    Text([if (years != null) '$years yrs', card.names('languages')].join('  ·  '), style: const TextStyle(fontSize: 12, color: AppColors.textMuted)),
                    if (card.feeLabel != null) ...[
                      const SizedBox(height: 4),
                      Text(card.feeLabel!, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13, color: AppColors.textDark)),
                    ],
                    const SizedBox(height: 8),
                    Text(open ? 'Accepting new patients' : 'Not accepting right now', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: open ? AppColors.progressActive : AppColors.sos)),
                  ],
                ),
              ),
              const Icon(Icons.chevron_right, color: AppColors.textMuted),
            ],
          ),
        ),
      ),
    );
  }
}
