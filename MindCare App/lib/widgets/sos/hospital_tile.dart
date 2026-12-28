import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/theme/app_colors.dart';
import '../../models/hospital_data.dart';
import '../motion/motion.dart';

class HospitalTile extends StatelessWidget {
  const HospitalTile({super.key, required this.hospital, required this.onCall});
  final Hospital hospital;
  final VoidCallback onCall;

  @override
  Widget build(BuildContext context) {
    return PressScale(
      child: Container(
        margin: const EdgeInsets.only(bottom: 12),
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(20)),
        child: Row(
          children: [
            Container(
              width: 44,
              height: 44,
              decoration: BoxDecoration(color: const Color(0xFFF6D9CE), borderRadius: BorderRadius.circular(14)),
              child: const Icon(Icons.local_hospital_outlined, color: AppColors.sos, size: 20),
            ),
            const SizedBox(width: 14),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    hospital.name,
                    style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14, color: AppColors.textDark),
                  ),
                  const SizedBox(height: 2),
                  Text(hospital.address, style: const TextStyle(fontSize: 12, color: AppColors.textMuted)),
                  if (hospital.openingHours.isNotEmpty) Text(hospital.openingHours, style: const TextStyle(fontSize: 12, color: AppColors.textMuted)),
                  const SizedBox(height: 4),
                  Text(
                    hospital.phoneNumber,
                    style: const TextStyle(fontSize: 12, color: AppColors.progressActive, fontWeight: FontWeight.w600),
                  ),
                  if (hospital.mapUrl != null)
                    InkWell(
                      onTap: () => launchUrl(hospital.mapUrl!, mode: LaunchMode.externalApplication),
                      child: const Padding(
                        padding: EdgeInsets.only(top: 4),
                        child: Text('Open in Maps', style: TextStyle(fontSize: 12, color: AppColors.textDark, decoration: TextDecoration.underline)),
                      ),
                    ),
                ],
              ),
            ),
            Material(
              color: const Color(0xFFFFE3AC),
              shape: const CircleBorder(),
              clipBehavior: Clip.antiAlias,
              child: InkWell(
                onTap: onCall,
                child: const SizedBox(width: 42, height: 42, child: Icon(Icons.phone, color: AppColors.progressActive, size: 18)),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
