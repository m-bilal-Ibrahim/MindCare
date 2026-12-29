import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../widgets/motion/motion.dart';
import '../../widgets/motion/page_band.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/app_feedback.dart';
import '../../core/utils/date_labels.dart';
import '../../main.dart';
import '../../models/therapy_data.dart';
import '../../providers/therapy_provider.dart';
import '../../widgets/care/day_chip.dart';
import '../../widgets/care/meeting_widgets.dart';
import '../../widgets/care/slot_tile.dart';
import '../../widgets/care/therapist_card.dart';
import '../../widgets/common/async_view.dart';
import '../../widgets/common/page_skeletons.dart';
import '../../widgets/common/primary_button.dart';
import '../../widgets/common/sos_button.dart';
import '../payments/manual_payment_screen.dart';
import 'browse_therapists_screen.dart';
import 'cancel_session_screen.dart';
import 'in_session_screen.dart';
import 'past_sessions_screen.dart';
import 'reschedule_screen.dart';
import 'your_program_screen.dart';

/// Upcoming sessions and the psychologist's free slots (/appointments/).
class ScheduleScreen extends StatefulWidget {
  const ScheduleScreen({super.key});

  @override
  State<ScheduleScreen> createState() => _ScheduleScreenState();
}

class _ScheduleScreenState extends State<ScheduleScreen> {
  int _version = 0;
  bool _busy = false;

  /// Opens [screen] and reloads on the way back.
  Future<void> _push(Widget screen) async {
    await Navigator.of(context).push(MaterialPageRoute(builder: (_) => MobileFrame(child: screen)));
    if (mounted) setState(() => _version++);
  }

  Future<void> _do(Future<void> Function() call, String success) async {
    setState(() => _busy = true);
    final ok = await runAction(context, call, success: success);
    if (!mounted) return;
    setState(() {
      _busy = false;
      // A slot may just have been taken: reload after a failure too.
      if (!ok) _version++;
    });
  }

  @override
  Widget build(BuildContext context) {
    return AsyncView<void>(
      page: true,
      title: 'SCHEDULE',
      skeleton: const ScheduleSkeleton(),
      key: ValueKey(_version),
      load: () => context.read<TherapyProvider>().loadSchedule(),
      builder: (context, _, __) => _buildBody(context),
    );
  }

  Widget _buildBody(BuildContext context) {
    final provider = context.watch<TherapyProvider>();
    final therapist = provider.current;
    final open = provider.openSessions;
    final next = provider.nextConfirmed;
    final slot = provider.selectedSlot;
    final info = provider.slotInfo;
    final weekDays = TherapyProvider.weekDays;
    final selectedDay = weekDays[provider.selectedDayIndex];

    final bookable = info?['bookable'] == true;
    final full = (info?['upcoming_sessions'] as int? ?? 0) >= (info?['max_upcoming_sessions'] as int? ?? 2);
    final slots = provider.availabilityForSelectedDay;
    final nextOpen = provider.firstOpenDay;
    final canRequest = therapist != null && bookable && !full && nextOpen >= 0;

    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: Stack(
          children: [
            ListView(
              padding: const EdgeInsets.fromLTRB(24, 8, 24, 170),
              children: cascade([
                Row(
                  children: [
                    IconButton(
                      onPressed: () => Navigator.of(context).maybePop(),
                      icon: const Icon(Icons.chevron_left, color: AppColors.textDark),
                    ),
                    const Expanded(
                      child: Text(
                        'SCHEDULE',
                        textAlign: TextAlign.center,
                        style: TextStyle(letterSpacing: 1, color: AppColors.textLabel, fontWeight: FontWeight.w600, fontSize: 12),
                      ),
                    ),
                    IconButton(
                      onPressed: () => _push(const YourProgramScreen()),
                      icon: const Icon(Icons.more_horiz, color: AppColors.textDark),
                    ),
                  ],
                ),
                const SizedBox(height: 8),
                if (therapist == null)
                  MessageView(
                    text: provider.pendingCare == null
                        ? 'You need an accepted psychologist before booking a session.'
                        : 'Your care request is waiting for an answer. Booking opens once it is accepted.',
                    icon: Icons.person_search_outlined,
                    actionLabel: 'Find a therapist',
                    onAction: () => _push(const BrowseTherapistsScreen()),
                  )
                else
                  PageBand(
                    title: "${therapist.name.replaceFirst('Dr. ', '')}'s week",
                    subtitle: bookable ? 'PKR ${info!['fee_pkr']} for ${info['session_minutes']} minutes' : 'Pick a time that works for you.',
                    colors: BandColors.schedule,
                    trailing: RippleRings(size: 104, rings: 2, color: Colors.white, child: TherapistAvatar(therapist: therapist, radius: 30)),
                  ),
                const SizedBox(height: 8),
                Align(
                  alignment: Alignment.centerRight,
                  child: TextButton(onPressed: () => _push(const PastSessionsScreen()), child: const Text('Past sessions', style: TextStyle(color: AppColors.textDark))),
                ),
                if (next == null)
                  Container(
                    padding: const EdgeInsets.all(18),
                    decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(20)),
                    child: Row(
                      children: [
                        const FloatBob(distance: 4, child: Icon(Icons.event_available_outlined, color: AppColors.progressActive)),
                        const SizedBox(width: 12),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              const Text('No confirmed session', style: TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark)),
                              const SizedBox(height: 2),
                              Text('Request a time below. It shows here once it is confirmed.', style: AppTextStyles.body(size: 12)),
                            ],
                          ),
                        ),
                      ],
                    ),
                  )
                else
                  _nextCard(next),
                for (final s in open.where((s) => s != next)) _requestCard(s),
                if (therapist != null) ...[
                  const SizedBox(height: 22),
                  Text('REQUEST A TIME · ${DateLabels.monthShort(selectedDay.day).toUpperCase()}', style: AppTextStyles.label()),
                  const SizedBox(height: 12),
                  SizedBox(
                    height: 74,
                    child: ListView.builder(
                      scrollDirection: Axis.horizontal,
                      itemCount: weekDays.length,
                      itemBuilder: (context, index) => DayChip(
                        label: weekDays[index].label,
                        date: weekDays[index].date,
                        selected: index == provider.selectedDayIndex,
                        hasTimes: provider.availabilityFor(weekDays[index].day).isNotEmpty,
                        onTap: () => context.read<TherapyProvider>().selectDay(index),
                      ),
                    ),
                  ),
                  const SizedBox(height: 20),
                  Wrap(
                    alignment: WrapAlignment.spaceBetween,
                    crossAxisAlignment: WrapCrossAlignment.center,
                    spacing: 12,
                    children: [
                      Text('AVAILABILITY', style: AppTextStyles.label()),
                      if (bookable && !full) const _LegendDot(label: 'has open times'),
                    ],
                  ),
                  const SizedBox(height: 12),
                  if (!bookable || full || slots.isEmpty)
                    Container(
                      padding: const EdgeInsets.all(18),
                      decoration: BoxDecoration(color: AppColors.cardBackground, borderRadius: BorderRadius.circular(18)),
                      child: Text(
                        !bookable
                            ? "Your psychologist hasn't opened bookings yet."
                            : full
                                ? 'You have the maximum number of upcoming sessions. Cancel one to book a different time.'
                                : nextOpen < 0
                                    ? 'No open times in the next 30 days. Ask your psychologist in Messages to add some.'
                                    : 'No open times on this day.',
                        style: AppTextStyles.body(size: 13),
                      ),
                    )
                  else
                    GridView.count(
                      crossAxisCount: 2,
                      shrinkWrap: true,
                      physics: const NeverScrollableScrollPhysics(),
                      mainAxisSpacing: 10,
                      crossAxisSpacing: 10,
                      childAspectRatio: 3.1,
                      children: [
                        for (final ScheduleSlot s in slots)
                          SlotTile(key: ValueKey(s.iso), slot: s, selected: slot?.iso == s.iso, onTap: () => context.read<TherapyProvider>().selectSlot(s)),
                      ],
                    ),
                  if (bookable && !full && slots.isEmpty && nextOpen >= 0) ...[
                    const SizedBox(height: 12),
                    OutlinedButton.icon(
                      onPressed: () => provider.selectDay(nextOpen),
                      icon: const Icon(Icons.event_available_outlined, size: 18, color: AppColors.textDark),
                      label: Text(
                        'Go to ${weekDays[nextOpen].label} ${weekDays[nextOpen].date} ${DateLabels.monthShort(weekDays[nextOpen].day)}, the next open day',
                        style: const TextStyle(color: AppColors.textDark, fontWeight: FontWeight.w600),
                      ),
                      style: OutlinedButton.styleFrom(minimumSize: const Size.fromHeight(50), side: const BorderSide(color: AppColors.progressActive)),
                    ),
                  ],
                ],
              ]),
            ),
            // Always there while booking is possible, so the way to ask for a
            // time is never hidden.
            if (!canRequest)
              const Positioned(right: 16, bottom: 24, child: SosButton())
            else
              Positioned(
                left: 0,
                right: 0,
                bottom: 0,
                child: Container(
                  padding: const EdgeInsets.fromLTRB(24, 14, 24, 20),
                  decoration: BoxDecoration(
                    color: Colors.white,
                    borderRadius: const BorderRadius.vertical(top: Radius.circular(24)),
                    boxShadow: [BoxShadow(color: AppColors.primaryDark.withValues(alpha: 0.08), blurRadius: 18, offset: const Offset(0, -6))],
                  ),
                  child: Row(
                    children: [
                      Expanded(
                        child: Text(
                          slot == null ? 'Choose a free time above' : '${selectedDay.label}, ${DateLabels.monthShort(selectedDay.day)} ${selectedDay.date} · ${slot.time}',
                          style: const TextStyle(fontWeight: FontWeight.w600, color: AppColors.textDark, fontSize: 13),
                        ),
                      ),
                      const SizedBox(width: 12),
                      SizedBox(
                        width: 140,
                        child: PrimaryButton(
                          label: 'Request time',
                          icon: null,
                          loading: _busy,
                          onPressed: () => slot == null ? showMessage(context, 'Choose a free time first.') : _do(provider.requestSession, "Requested. You'll be notified when it's confirmed."),
                        ),
                      ),
                      const SizedBox(width: 8),
                      const SosButton(),
                    ],
                  ),
                ),
              ),
          ],
        ),
      ),
    );
  }

  String _payLabel(String? payment) => switch (payment) {
        'unpaid' => ' · Payment required',
        'awaiting_confirmation' => ' · Payment being checked',
        'paid' => ' · Paid',
        'refund_pending' => ' · Refund on its way',
        'refunded' => ' · Refunded',
        _ => '',
      };

  List<Widget> _payButton(Map<String, dynamic> s) {
    final payment = s['payment_status'] as String?;
    if (payment != 'unpaid' && payment != 'awaiting_confirmation') return const [];
    return [
      TextButton(
        onPressed: () => _push(ManualPaymentScreen(sessionId: s['id'] as int, startsAt: DateTime.parse(s['starts_at'] as String).toLocal())),
        child: Text(payment == 'unpaid' ? 'Pay' : 'Payment status'),
      ),
    ];
  }

  Widget _nextCard(Map<String, dynamic> s) {
    ButtonStyle white() => OutlinedButton.styleFrom(
          backgroundColor: Colors.white,
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
          side: BorderSide.none,
          padding: const EdgeInsets.symmetric(vertical: 14),
        );
    final name = (s['psychologist'] as Map<String, dynamic>)['full_name'];

    return Container(
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(color: const Color(0xFFFFE3AC), borderRadius: BorderRadius.circular(20)),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text('NEXT CONFIRMED', style: AppTextStyles.label()),
                    const SizedBox(height: 6),
                    Text(sessionTimeLabel(s['starts_at'] as String), style: AppTextStyles.heading(size: 22)),
                  ],
                ),
              ),
              JoinButton(session: s),
            ],
          ),
          const SizedBox(height: 4),
          Text('Online · $name${_payLabel(s['payment_status'] as String?)}', style: AppTextStyles.body(size: 12)),
          const SizedBox(height: 8),
          MeetingInfo(session: s),
          Wrap(
            children: [
              TextButton(onPressed: () => _push(InSessionScreen(session: s)), child: const Text('Session details')),
              ..._payButton(s),
            ],
          ),
          const SizedBox(height: 8),
          Row(
            children: [
              Expanded(
                child: OutlinedButton(
                  onPressed: () => _push(const RescheduleScreen()),
                  style: white(),
                  child: const Text('Reschedule', style: TextStyle(color: AppColors.textDark, fontWeight: FontWeight.w600, fontSize: 13)),
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: OutlinedButton(
                  onPressed: () => _push(CancelSessionScreen(session: s)),
                  style: white(),
                  child: const Text('Cancel · with note', style: TextStyle(color: AppColors.sos, fontWeight: FontWeight.w600, fontSize: 13)),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _requestCard(Map<String, dynamic> s) {
    final status = s['status'] as String;
    final label = switch (status) { 'requested' => 'awaiting confirmation', 'proposed' => 'new time proposed', _ => 'confirmed' };
    return Container(
      margin: const EdgeInsets.only(top: 14),
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(20)),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            width: 36,
            height: 36,
            decoration: BoxDecoration(color: const Color(0xFFF0DEB9), borderRadius: BorderRadius.circular(10)),
            child: const Icon(Icons.schedule, size: 17, color: AppColors.textDark),
          ),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('${sessionTimeLabel(s['starts_at'] as String)} · $label', style: const TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark)),
                const SizedBox(height: 4),
                Text('${s['duration_minutes']} min · PKR ${s['fee_pkr']}${_payLabel(s['payment_status'] as String?)}', style: AppTextStyles.body(size: 12)),
                if (status == 'confirmed') ...[
                  const SizedBox(height: 6),
                  MeetingInfo(session: s),
                  const SizedBox(height: 6),
                  JoinButton(session: s),
                ],
                Wrap(
                  spacing: 4,
                  children: [
                    if (status == 'proposed')
                      TextButton(
                        onPressed: _busy ? null : () => _do(() => context.read<TherapyProvider>().acceptSession(s['id'] as int), 'New time accepted.'),
                        child: const Text('Accept new time'),
                      ),
                    if (status == 'confirmed') TextButton(onPressed: () => _push(InSessionScreen(session: s)), child: const Text('Session details')),
                    ..._payButton(s),
                    TextButton(onPressed: () => _push(CancelSessionScreen(session: s)), child: const Text('Cancel', style: TextStyle(color: AppColors.sos))),
                  ],
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _LegendDot extends StatelessWidget {
  const _LegendDot({required this.label});
  final String label;

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Container(
          width: 7,
          height: 7,
          decoration: const BoxDecoration(color: AppColors.accent, shape: BoxShape.circle),
        ),
        const SizedBox(width: 4),
        Text(label, style: const TextStyle(fontSize: 11, color: AppColors.textMuted)),
      ],
    );
  }
}
