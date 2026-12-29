import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';
import '../../widgets/common/skeleton.dart';
import '../../widgets/common/page_skeletons.dart';
import '../../core/services/api_client.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../models/hospital_data.dart';
import '../../widgets/common/async_view.dart';
import '../../widgets/sos/hospital_tile.dart';

class NearbyHospitalsScreen extends StatelessWidget {
  const NearbyHospitalsScreen({super.key});

  /// Opens the phone's own dialer, pre-filled with the hospital's
  /// number — MindCare never places the call itself, same approach
  /// as the SOS helpline.
  Future<void> _callHospital(BuildContext context, String number) async {
    final uri = Uri(scheme: 'tel', path: number);
    final launched = await launchUrl(uri);
    if (!launched && context.mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text("Couldn't open the dialer. Call $number directly.")),
      );
    }
  }

  static Future<List<Hospital>> _load() async {
    final body = await ApiClient.instance.get('/emergency/resources/') as Map<String, dynamic>;
    return [for (final h in (body['hospitals'] as List? ?? const []).whereType<Map<String, dynamic>>()) _hospital(h)];
  }

  static Hospital _hospital(Map<String, dynamic> h) {
    final lat = h['latitude'], lon = h['longitude'];
    return Hospital(
      name: h['name'] as String? ?? '',
      address: [h['address'], h['city']].whereType<String>().where((s) => s.isNotEmpty).join(', '),
      phoneNumber: h['phone'] as String? ?? '',
      openingHours: h['opening_hours'] as String? ?? '',
      mapUrl: lat == null || lon == null ? null : Uri.https('www.google.com', '/maps/search/', {'api': '1', 'query': '$lat,$lon'}),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(24, 8, 24, 30),
          children: [
            Row(
              children: [
                IconButton(
                  onPressed: () => Navigator.of(context).maybePop(),
                  icon: const Icon(Icons.chevron_left, color: AppColors.textDark),
                ),
                const Expanded(
                  child: Text(
                    'NEARBY HOSPITALS',
                    textAlign: TextAlign.center,
                    style: TextStyle(letterSpacing: 1, color: AppColors.textLabel, fontWeight: FontWeight.w600, fontSize: 12),
                  ),
                ),
                const SizedBox(width: 48),
              ],
            ),
            const SizedBox(height: 8),
            Text('Help, close by.', style: AppTextStyles.heading(size: 26)),
            const SizedBox(height: 6),
            Text('Hospitals MindCare lists for your area. Distances are not available yet.', style: AppTextStyles.body()),
            const SizedBox(height: 20),
            AsyncView<List<Hospital>>(
              skeleton: const ListSkeleton(count: 3, leading: 44, lines: 3, trailing: SkeletonBox(height: 42, circle: true)),
              load: _load,
              builder: (context, hospitals, _) => Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  if (hospitals.isEmpty) Text("We don't have hospitals for your area yet.", style: AppTextStyles.body(size: 13)),
                  for (final hospital in hospitals) HospitalTile(hospital: hospital, onCall: () => _callHospital(context, hospital.phoneNumber)),
                ],
              ),
            ),
            const SizedBox(height: 14),
            // The verified emergency number is always offered.
              Container(
                padding: const EdgeInsets.all(18),
                decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(20)),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('In an emergency', style: TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark)),
                    const SizedBox(height: 4),
                    Text('Call Rescue 1122 for an ambulance, any time.', style: AppTextStyles.body(size: 13)),
                    const SizedBox(height: 14),
                    SizedBox(
                      width: double.infinity,
                      child: ElevatedButton.icon(
                        onPressed: () => _callHospital(context, '1122'),
                        icon: const Icon(Icons.call, color: Colors.white, size: 18),
                        label: const Text('Call 1122', style: TextStyle(color: Colors.white, fontWeight: FontWeight.w700)),
                        style: ElevatedButton.styleFrom(
                          backgroundColor: AppColors.sos,
                          padding: const EdgeInsets.symmetric(vertical: 14),
                          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
                        ),
                      ),
                    ),
                  ],
                ),
              ),
          ],
        ),
      ),
    );
  }
}