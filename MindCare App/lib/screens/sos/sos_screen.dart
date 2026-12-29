import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/constants/emergency_numbers.dart';
import '../../core/services/api_client.dart';
import '../../core/services/chat_api.dart' show EmergencyResources;
import '../../core/utils/app_feedback.dart';
import '../../main.dart';
import 'emergency_contacts_screen.dart';
import 'nearby_hospitals_screen.dart';

/// SOS: helplines, nearby help and the alert to the patient's psychologist
/// and emergency contacts, all from /emergency/. The verified national
/// numbers stay on screen when the server has none or can't be reached.
class SosScreen extends StatefulWidget {
  const SosScreen({super.key});

  @override
  State<SosScreen> createState() => _SosScreenState();
}

class _SosScreenState extends State<SosScreen> {
  EmergencyResources? _resources;
  String? _loadError;
  bool _sending = false;

  /// The alert the server recorded after "Send SOS alert".
  Map<String, dynamic>? _alert;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final body = await ApiClient.instance.get('/emergency/resources/') as Map<String, dynamic>;
      if (mounted) {
        setState(() {
          _resources = EmergencyResources.fromJson(body);
          _loadError = null;
        });
      }
    } on ApiException catch (e) {
      if (mounted) setState(() => _loadError = e.message);
    } catch (_) {
      // Keep the fixed numbers on screen.
    }
  }

  Future<void> _send() async {
    setState(() => _sending = true);
    await runAction(context, () async {
      final body = await ApiClient.instance.post('/emergency/sos/', const {}) as Map<String, dynamic>;
      _resources = EmergencyResources.fromJson(body);
      final alert = body['alert'];
      _alert = alert is Map<String, dynamic> ? alert : null;
      if (_alert == null && mounted) showMessage(context, "Your alert couldn't be recorded. Please call one of the numbers.");
    });
    if (mounted) setState(() => _sending = false);
  }

  Future<void> _imSafe() async {
    final ok = await runAction(context, () => ApiClient.instance.post('/emergency/sos/${_alert!['id']}/cancel/', const {}), success: "Glad you're safe. The alert was cancelled.");
    if (ok && mounted) setState(() => _alert = null);
  }

  List<EmergencyNumber> get _numbers {
    final helplines = _resources?.helplines.where((h) => h.number.isNotEmpty).toList() ?? const [];
    if (helplines.isEmpty) return emergencyNumbers;
    return [
      for (final h in helplines) _number(h, Icons.favorite_border, const Color(0xFFC81E1E)),
    ];
  }

  static EmergencyNumber _number(({String name, String number, String detail}) h, IconData icon, Color color) =>
      EmergencyNumber(name: h.name, display: h.number, dial: h.number.replaceAll(RegExp(r'[^0-9+]'), ''), description: h.detail, icon: icon, color: color);

  /// Opens the phone's own dialer, pre-filled with the number. MindCare never
  /// places the call itself: the person sees the number, confirms, and calls
  /// through their normal phone app.
  Future<void> _call(BuildContext context, EmergencyNumber number) async {
    final launched = await launchUrl(Uri(scheme: 'tel', path: number.dial));
    if (!launched && context.mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text("Couldn't open the dialer. Call ${number.display} directly.")),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final numbers = _numbers;
    final helpline = numbers.first;
    final resources = _resources;
    final hospitals = [
      for (final h in resources?.hospitals ?? const []) if (h.number.isNotEmpty) _number(h, Icons.local_hospital_outlined, const Color(0xFFB3201C)),
    ];
    final organisations = [
      for (final n in resources?.ngos ?? const []) if (n.number.isNotEmpty) _number(n, Icons.volunteer_activism_outlined, const Color(0xFFBE4E0C)),
    ];

    return Scaffold(
      backgroundColor: const Color(0xFFF7DCD6),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(20, 8, 20, 32),
          children: [
            Row(
              children: [
                GestureDetector(
                  onTap: () => Navigator.of(context).maybePop(),
                  child: Container(
                    width: 40,
                    height: 40,
                    decoration: const BoxDecoration(color: Colors.white, shape: BoxShape.circle),
                    child: const Icon(Icons.close, size: 18, color: Color(0xFF3A2620)),
                  ),
                ),
                const Expanded(
                  child: Text(
                    'YOU ARE SAFE HERE',
                    textAlign: TextAlign.center,
                    style: TextStyle(letterSpacing: 1, color: Color(0xFFB3201C), fontWeight: FontWeight.w700, fontSize: 12),
                  ),
                ),
                const SizedBox(width: 40),
              ],
            ),
            const SizedBox(height: 24),
            const Text.rich(
              TextSpan(
                style: TextStyle(color: Color(0xFFB3201C), fontSize: 30, fontFamily: 'serif', height: 1.25),
                children: [
                  TextSpan(text: "We're with you,\n"),
                  TextSpan(text: 'right now.', style: TextStyle(fontStyle: FontStyle.italic, color: Color(0xFFB3201C))),
                ],
              ),
              textAlign: TextAlign.center,
            ),
            const SizedBox(height: 14),
            const Text(
              'Talk to someone now, or call emergency services if you or someone else is in danger.',
              textAlign: TextAlign.center,
              style: TextStyle(color: Color(0xFFC17A63), fontSize: 14, height: 1.4),
            ),
            const SizedBox(height: 34),
            Center(
              child: Semantics(
                button: true,
                label: 'Call ${helpline.name}, ${helpline.display}',
                child: GestureDetector(
                  onTap: () => _call(context, helpline),
                  child: Container(
                    width: 220,
                    height: 220,
                    decoration: BoxDecoration(shape: BoxShape.circle, color: const Color(0xFFF0C3B8).withValues(alpha: 0.5)),
                    child: Center(
                      child: Container(
                        width: 180,
                        height: 180,
                        decoration: const BoxDecoration(
                          shape: BoxShape.circle,
                          gradient: RadialGradient(colors: [Color(0xFFC96A50), Color(0xFFA81C18)]),
                        ),
                        child: Column(
                          mainAxisAlignment: MainAxisAlignment.center,
                          children: [
                            const Text('Call a person', style: TextStyle(color: Colors.white, fontSize: 20, fontFamily: 'serif')),
                            const SizedBox(height: 6),
                            Text(helpline.display, style: const TextStyle(color: Colors.white, fontSize: 13, fontWeight: FontWeight.w600)),
                            const SizedBox(height: 6),
                            const Text('TAP TO CALL', style: TextStyle(color: Colors.white70, fontSize: 10, letterSpacing: 1, fontWeight: FontWeight.w700)),
                          ],
                        ),
                      ),
                    ),
                  ),
                ),
              ),
            ),
            const SizedBox(height: 32),
            if (resources != null) ...[
              Text(resources.message, textAlign: TextAlign.center, style: const TextStyle(color: Color(0xFF3A2620), fontWeight: FontWeight.w600, fontSize: 13)),
              const SizedBox(height: 12),
            ],
            if (_alert == null)
              FilledButton.icon(
                onPressed: _sending ? null : _send,
                style: FilledButton.styleFrom(backgroundColor: const Color(0xFFA81C18), padding: const EdgeInsets.symmetric(vertical: 14)),
                icon: const Icon(Icons.notifications_active_outlined),
                label: Text(_sending ? 'Sending…' : 'Send SOS alert'),
              )
            else
              Container(
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(18)),
                child: Column(
                  children: [
                    Text(
                      'Alert sent. Emergency contacts emailed: ${_alert!['contacts_notified'] ?? 0}.'
                      '${_alert!['psychologist_notified'] == true ? ' Your psychologist was notified.' : ''}',
                      textAlign: TextAlign.center,
                    ),
                    const SizedBox(height: 10),
                    OutlinedButton(onPressed: _imSafe, child: const Text("I'm safe", style: TextStyle(color: Color(0xFF3A2620)))),
                  ],
                ),
              ),
            TextButton(
              onPressed: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => const MobileFrame(child: EmergencyContactsScreen()))),
              child: const Text('Emergency contacts', style: TextStyle(color: Color(0xFFB3201C), fontWeight: FontWeight.w700)),
            ),
            TextButton(
              onPressed: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => const MobileFrame(child: NearbyHospitalsScreen()))),
              child: const Text('Nearby hospitals', style: TextStyle(color: Color(0xFFB3201C), fontWeight: FontWeight.w700)),
            ),
            if (_loadError != null)
              TextButton(onPressed: _load, child: Text('$_loadError Tap to try again.', textAlign: TextAlign.center, style: const TextStyle(color: Color(0xFF8A6D65), fontSize: 12))),
            const SizedBox(height: 12),
            const Text(
              'EMERGENCY NUMBERS',
              style: TextStyle(letterSpacing: 1, color: Color(0xFFB3201C), fontWeight: FontWeight.w700, fontSize: 12),
            ),
            const SizedBox(height: 12),
            for (final number in numbers) _NumberTile(number: number, onTap: () => _call(context, number)),
            for (final (title, list) in [('HOSPITALS NEAR YOU', hospitals), ('ORGANISATIONS THAT CAN HELP', organisations)])
              if (list.isNotEmpty) ...[
                const SizedBox(height: 16),
                Text(title, style: const TextStyle(letterSpacing: 1, color: Color(0xFFB3201C), fontWeight: FontWeight.w700, fontSize: 12)),
                const SizedBox(height: 12),
                for (final number in list) _NumberTile(number: number, onTap: () => _call(context, number)),
              ],
          ],
        ),
      ),
    );
  }
}

class _NumberTile extends StatelessWidget {
  const _NumberTile({required this.number, required this.onTap});
  final EmergencyNumber number;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Material(
        color: Colors.white,
        borderRadius: BorderRadius.circular(18),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: onTap,
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Row(
              children: [
                Container(
                  width: 44,
                  height: 44,
                  decoration: BoxDecoration(color: number.color, borderRadius: BorderRadius.circular(12)),
                  child: Icon(number.icon, color: Colors.white, size: 20),
                ),
                const SizedBox(width: 14),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(number.name, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14, color: Color(0xFF3A2620))),
                      const SizedBox(height: 2),
                      Text(number.display, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13, color: Color(0xFFB3201C))),
                      const SizedBox(height: 2),
                      Text(number.description, style: const TextStyle(fontSize: 12, color: Color(0xFF8A6D65))),
                    ],
                  ),
                ),
                const SizedBox(width: 10),
                Container(
                  width: 40,
                  height: 40,
                  decoration: const BoxDecoration(color: Color(0xFFF7DCD6), shape: BoxShape.circle),
                  child: const Icon(Icons.call, size: 18, color: Color(0xFFB3201C)),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
