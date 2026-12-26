import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/services/api_client.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/app_feedback.dart';
import '../../core/utils/date_labels.dart';
import '../../main.dart';
import '../../providers/therapy_provider.dart';
import '../../widgets/common/async_view.dart';
import '../../widgets/common/primary_button.dart';
import '../../widgets/common/sos_button.dart';
import '../payments/manual_payment_screen.dart';
import 'browse_therapists_screen.dart';
import 'past_sessions_screen.dart';

typedef _Data = ({Map<String, dynamic>? slots, List<Map<String, dynamic>> upcoming});

/// "Fri 2 Jan · 5:00 PM" in the phone's timezone.
String sessionTimeLabel(String iso) {
  final t = DateTime.parse(iso).toLocal();
  return '${DateLabels.weekdayShort(t)} ${t.day}/${t.month} · ${DateLabels.time(t)}';
}

/// My upcoming sessions and the psychologist's free slots (/appointments/).
class ScheduleScreen extends StatefulWidget {
  const ScheduleScreen({super.key});

  @override
  State<ScheduleScreen> createState() => _ScheduleScreenState();
}

class _ScheduleScreenState extends State<ScheduleScreen> {
  int _version = 0;
  String? _slot;
  bool _busy = false;

  Future<_Data> _load() async {
    final api = ApiClient.instance;
    final sessions = rowsOf(await api.get('/appointments/sessions/'));
    final upcoming = sessions.where((s) => const {'requested', 'proposed', 'confirmed'}.contains(s['status'])).toList()
      ..sort((a, b) => (a['starts_at'] as String).compareTo(b['starts_at'] as String));
    final current = (await api.get('/relationships/current/') as Map<String, dynamic>)['relationship'];
    final slots = current == null ? null : await api.get('/appointments/slots/') as Map<String, dynamic>;
    return (slots: slots, upcoming: upcoming);
  }

  Future<void> _do(Future<void> Function() call, String success) async {
    setState(() => _busy = true);
    await runAction(context, call, success: success);
    if (!mounted) return;
    context.read<TherapyProvider>().load();
    // Reload either way: a slot may just have been taken.
    setState(() {
      _busy = false;
      _slot = null;
      _version++;
    });
  }

  Future<void> _cancel(Map<String, dynamic> s) async {
    final free = DateTime.tryParse(s['free_cancellation_until'] as String? ?? '');
    final late = free != null && DateTime.now().isAfter(free);
    final sure = await showDialog<bool>(
      context: context,
      builder: (dialog) => AlertDialog(
        title: const Text('Cancel this session?'),
        content: Text(late ? 'It is close to the start, so this will count as a late cancellation.' : 'The time is released for someone else.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(dialog, false), child: const Text('Keep it')),
          TextButton(onPressed: () => Navigator.pop(dialog, true), child: const Text('Cancel session', style: TextStyle(color: AppColors.sos))),
        ],
      ),
    );
    if (sure == true && mounted) await _do(() => ApiClient.instance.post('/appointments/sessions/${s['id']}/cancel/', const {}), 'Session cancelled.');
  }

  Future<void> _pay(Map<String, dynamic> s) async {
    await Navigator.of(context).push(MaterialPageRoute(builder: (_) => MobileFrame(child: ManualPaymentScreen(sessionId: s['id'] as int, startsAt: DateTime.parse(s['starts_at'] as String).toLocal()))));
    if (mounted) setState(() => _version++);
  }

  Future<void> _join(String link) async {
    if (!await launchUrl(Uri.parse(link), mode: LaunchMode.externalApplication) && mounted) showMessage(context, "Couldn't open the video link: $link");
  }

  void _push(Widget screen) => Navigator.of(context).push(MaterialPageRoute(builder: (_) => MobileFrame(child: screen)));

  Widget _session(Map<String, dynamic> s) {
    final status = s['status'] as String;
    final payment = s['payment_status'] as String?;
    final label = {'requested': 'Waiting for confirmation', 'proposed': 'New time proposed', 'confirmed': 'Confirmed'}[status] ?? status;
    return Card(
      color: Colors.white,
      margin: const EdgeInsets.only(bottom: 10),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(sessionTimeLabel(s['starts_at'] as String), style: AppTextStyles.heading(size: 18)),
            Text('${(s['psychologist'] as Map<String, dynamic>)['full_name']} · ${s['duration_minutes']} min · PKR ${s['fee_pkr']}', style: AppTextStyles.body(size: 13)),
            const SizedBox(height: 4),
            Text(
              '$label${payment == 'unpaid' ? ' · Not paid' : payment == 'awaiting_confirmation' ? ' · Payment being checked' : payment == 'paid' ? ' · Paid' : ''}',
              style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13),
            ),
            Wrap(
              spacing: 8,
              children: [
                if (s['video_link'] != null) TextButton(onPressed: () => _join(s['video_link'] as String), child: const Text('Join video call')),
                if (status == 'proposed') TextButton(onPressed: _busy ? null : () => _do(() => ApiClient.instance.post('/appointments/sessions/${s['id']}/accept/', const {}), 'New time accepted.'), child: const Text('Accept new time')),
                if (payment == 'unpaid' || payment == 'awaiting_confirmation') TextButton(onPressed: () => _pay(s), child: Text(payment == 'unpaid' ? 'Pay' : 'Payment status')),
                TextButton(onPressed: _busy ? null : () => _cancel(s), child: const Text('Cancel', style: TextStyle(color: AppColors.sos))),
              ],
            ),
          ],
        ),
      ),
    );
  }

  List<Widget> _booking(Map<String, dynamic>? data) {
    if (data == null) {
      return [MessageView(text: 'You need an accepted psychologist before booking a session.', icon: Icons.person_search_outlined, actionLabel: 'Find a therapist', onAction: () => _push(const BrowseTherapistsScreen()))];
    }
    if (data['bookable'] != true) return const [MessageView(text: "Your psychologist hasn't opened bookings yet.", icon: Icons.event_busy_outlined)];
    final slots = (data['slots'] as List? ?? const []).cast<String>();
    final full = (data['upcoming_sessions'] as int? ?? 0) >= (data['max_upcoming_sessions'] as int? ?? 2);
    if (full) return const [MessageView(text: 'You have the maximum number of upcoming sessions. Cancel one to book a different time.')];
    if (slots.isEmpty) return const [MessageView(text: 'No free times in the next 30 days.', icon: Icons.event_busy_outlined)];
    final byDay = <String, List<String>>{};
    for (final s in slots) {
      final t = DateTime.parse(s).toLocal();
      byDay.putIfAbsent('${DateLabels.weekdayShort(t)} ${t.day}/${t.month}', () => []).add(s);
    }
    return [
      Text('PKR ${data['fee_pkr']} for ${data['session_minutes']} minutes', style: AppTextStyles.body(size: 13)),
      for (final day in byDay.entries) ...[
        const SizedBox(height: 14),
        Text(day.key.toUpperCase(), style: AppTextStyles.label()),
        const SizedBox(height: 8),
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            for (final s in day.value)
              ChoiceChip(label: Text(DateLabels.time(DateTime.parse(s).toLocal())), selected: _slot == s, onSelected: (_) => setState(() => _slot = s)),
          ],
        ),
      ],
      const SizedBox(height: 18),
      PrimaryButton(
        label: _slot == null ? 'Pick a time' : 'Request ${sessionTimeLabel(_slot!)}',
        icon: null,
        loading: _busy,
        onPressed: _slot == null ? null : () => _do(() => ApiClient.instance.post('/appointments/sessions/', {'starts_at': _slot}), "Requested. You'll be notified when it's confirmed."),
      ),
    ];
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.background,
      appBar: AppBar(
        backgroundColor: AppColors.background,
        title: const Text('My sessions'),
        actions: [TextButton(onPressed: () => _push(const PastSessionsScreen()), child: const Text('Past'))],
      ),
      body: Stack(
        children: [
          ListView(
            padding: const EdgeInsets.fromLTRB(24, 8, 24, 110),
            children: [
              AsyncView<_Data>(
                key: ValueKey(_version),
                load: _load,
                builder: (context, data, _) => Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Text('UPCOMING', style: AppTextStyles.label()),
                    const SizedBox(height: 8),
                    if (data.upcoming.isEmpty) const MessageView(text: 'No upcoming sessions.', icon: Icons.event_outlined),
                    for (final s in data.upcoming) _session(s),
                    if (data.upcoming.isNotEmpty) Text('To move a session, cancel it and request a new time.', style: AppTextStyles.body(size: 12)),
                    const SizedBox(height: 20),
                    Text('BOOK A SESSION', style: AppTextStyles.label()),
                    const SizedBox(height: 8),
                    ..._booking(data.slots),
                  ],
                ),
              ),
            ],
          ),
          const Positioned(right: 16, bottom: 24, child: SosButton()),
        ],
      ),
    );
  }
}
