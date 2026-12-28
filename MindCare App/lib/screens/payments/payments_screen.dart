import 'package:flutter/material.dart';

import '../../core/services/api_client.dart';
import '../../core/services/payments_api.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/date_labels.dart';
import '../../main.dart';
import '../../models/payment_data.dart';
import '../../widgets/common/skeleton.dart';
import '../../widgets/motion/motion.dart';
import '../../widgets/payments/payment_widgets.dart';
import '../../widgets/wellness/wellness_widgets.dart' show WellnessError, WellnessMessage;
import 'manual_payment_screen.dart';
import 'receipt_screen.dart';
import 'ways_to_pay_screen.dart';

/// What there is to pay, on the dark top; every past payment on the sheet.
/// Paying happens on [ManualPaymentScreen]; a session is only paid once an
/// admin confirms it.
class PaymentsScreen extends StatefulWidget {
  const PaymentsScreen({super.key, this.api});
  final PaymentsApi? api;

  @override
  State<PaymentsScreen> createState() => _PaymentsScreenState();
}

enum _Filter {
  all('All'),
  paid('Paid'),
  refunds('Refunds');

  const _Filter(this.label);
  final String label;
}

class _PaymentsScreenState extends State<PaymentsScreen> {
  late final PaymentsApi _api = widget.api ?? PaymentsApi();
  PaymentSummary? _summary;
  List<Payment> _history = const [];
  ApiException? _error;
  _Filter _filter = _Filter.all;
  bool _searching = false;
  String _query = '';

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final results = await Future.wait([_api.summary(), _api.history()]);
      if (!mounted) return;
      setState(() {
        _summary = results[0] as PaymentSummary;
        _history = results[1] as List<Payment>;
        _error = null;
      });
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e);
    }
  }

  void _open(Widget screen) => Navigator.of(context).push(MaterialPageRoute(builder: (_) => MobileFrame(child: screen)));

  Future<void> _pay(UnpaidSession s) async {
    await Navigator.of(context).push(
      MaterialPageRoute(builder: (_) => MobileFrame(child: ManualPaymentScreen(sessionId: s.id, startsAt: s.startsAt, api: _api))),
    );
    if (mounted) _load();
  }

  List<Payment> get _shown {
    final q = _query.trim().toLowerCase();
    bool matches(Payment p) => q.isEmpty || p.psychologistName.toLowerCase().contains(q) || p.invoiceNumber.toLowerCase().contains(q);
    return [
      for (final p in _history)
        if ((_filter == _Filter.all || (p.status == 'paid') == (_filter == _Filter.paid)) && matches(p)) p,
    ];
  }

  @override
  Widget build(BuildContext context) {
    final s = _summary;
    final failed = s == null && _error != null;
    return PaymentScaffold(
      title: 'Payments',
      onRefresh: _load,
      header: s != null
          ? _header(s)
          : [
              if (failed) Text("Your payments couldn't be loaded.", style: AppTextStyles.body(color: Colors.white)) else const _HeaderSkeleton(),
            ],
      sheet: s != null
          ? _transactions()
          : [
              if (failed)
                WellnessError(message: _error!.message, sessionExpired: _error!.isSessionExpired, onRetry: _load)
              else
                Shimmer(
                  child: Column(
                    children: [for (var i = 0; i < 4; i++) const Padding(padding: EdgeInsets.only(bottom: 12), child: SkeletonBox(height: 62, radius: 20))],
                  ),
                ),
            ],
    );
  }

  // ----- Dark top -----

  List<Widget> _header(PaymentSummary s) {
    final unpaid = [...s.unpaid]..sort((a, b) => (a.startsAt ?? DateTime(9999)).compareTo(b.startsAt ?? DateTime(9999)));
    final due = unpaid.fold(0, (sum, u) => sum + u.feePkr);
    final faint = AppTextStyles.body(size: 14, color: Colors.white.withValues(alpha: 0.75));

    return [
      Row(
        children: [
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(unpaid.isEmpty ? 'Nothing to pay right now' : 'To pay', style: faint),
                const SizedBox(height: 6),
                BigAmount(due),
                const SizedBox(height: 18),
                Wrap(
                  spacing: 10,
                  runSpacing: 10,
                  children: [
                    if (unpaid.isNotEmpty) PaymentPill(label: 'Pay now', icon: Icons.arrow_circle_right, filled: true, onTap: () => _pay(unpaid.first)),
                    PaymentPill(label: 'Methods', icon: Icons.credit_card, onTap: () => _open(WaysToPayScreen(api: _api))),
                  ],
                ),
              ],
            ),
          ),
          const SizedBox(width: 8),
          // Bleeds off the right edge, like cards in a wallet.
          Transform.translate(offset: const Offset(24, 0), child: CardFan(onTap: () => _open(WaysToPayScreen(api: _api)))),
        ],
      ),
      const SizedBox(height: 24),
      for (final u in unpaid) ...[
        _strip(
          onTap: () => _pay(u),
          child: Row(
            children: [
              const Icon(Icons.event_outlined, color: Colors.white, size: 20),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('Session', style: TextStyle(color: Colors.white, fontWeight: FontWeight.w700)),
                    if (u.startsAt != null) Text('${DateLabels.long(u.startsAt!)}, ${DateLabels.time(u.startsAt!)}', style: faint.copyWith(fontSize: 12)),
                  ],
                ),
              ),
              Text(pkr(u.feePkr), style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w700)),
              const Icon(Icons.chevron_right, color: Colors.white70, size: 20),
            ],
          ),
        ),
        const SizedBox(height: 10),
      ],
      _strip(
        child: Row(
          children: [
            Expanded(child: _figure('Paid so far', pkr(s.totalPaidPkr))),
            Expanded(child: _figure('Refunded', pkr(s.totalRefundedPkr))),
            Expanded(child: _figure('Sessions', '${s.sessionsCompleted}')),
          ],
        ),
      ),
    ];
  }

  Widget _strip({required Widget child, VoidCallback? onTap}) => PressScale(
    radius: 22,
    tint: AppColors.moodHopeful,
    onTap: onTap,
    child: Container(
      width: double.infinity,
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
      decoration: BoxDecoration(color: Colors.white.withValues(alpha: 0.11), borderRadius: BorderRadius.circular(22)),
      child: child,
    ),
  );

  Widget _figure(String label, String value) => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      Text(label, style: AppTextStyles.body(size: 12, color: Colors.white.withValues(alpha: 0.75))),
      const SizedBox(height: 3),
      FittedBox(
        fit: BoxFit.scaleDown,
        child: Text(value, style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w700, fontSize: 15)),
      ),
    ],
  );

  // ----- Sheet -----

  List<Widget> _transactions() {
    final shown = _shown;
    return [
      Row(
        children: [
          Expanded(child: Text('Transactions', style: AppTextStyles.heading(size: 20))),
          IconButton(
            tooltip: _searching ? 'Close search' : 'Search',
            onPressed: () => setState(() {
              _searching = !_searching;
              _query = '';
            }),
            icon: Icon(_searching ? Icons.close : Icons.search, color: AppColors.textDark),
          ),
        ],
      ),
      if (_searching)
        Padding(
          padding: const EdgeInsets.only(top: 4, bottom: 6),
          child: TextField(
            autofocus: true,
            onChanged: (v) => setState(() => _query = v),
            decoration: const InputDecoration(hintText: 'Psychologist or invoice number', prefixIcon: Icon(Icons.search, color: AppColors.textMuted)),
          ),
        ),
      const SizedBox(height: 8),
      Align(
        alignment: Alignment.centerLeft,
        child: PaymentSegments(
          labels: [for (final f in _Filter.values) f.label],
          selected: _filter.index,
          onSelect: (i) => setState(() => _filter = _Filter.values[i]),
        ),
      ),
      const SizedBox(height: 14),
      if (_history.isEmpty)
        const WellnessMessage(icon: Icons.receipt_long_outlined, title: 'No payments yet', body: 'Receipts for paid sessions appear here.')
      else if (shown.isEmpty)
        Padding(
          padding: const EdgeInsets.symmetric(vertical: 24),
          child: Text('Nothing matches.', textAlign: TextAlign.center, style: AppTextStyles.body()),
        )
      else
        for (final (i, p) in shown.indexed)
          Reveal(
            key: ValueKey(p.id),
            index: i < 8 ? i : 0,
            step: 45,
            child: _TransactionRow(
              payment: p,
              color: paymentCardColors[i % paymentCardColors.length],
              onTap: () => _open(ReceiptScreen(paymentId: p.id, api: _api)),
            ),
          ),
    ];
  }
}

class _TransactionRow extends StatelessWidget {
  const _TransactionRow({required this.payment, required this.color, required this.onTap});
  final Payment payment;
  final Color color;
  final VoidCallback onTap;

  static String _initials(String name) {
    final words = name.replaceFirst(RegExp(r'^Dr\.?\s+', caseSensitive: false), '').split(RegExp(r'\s+')).where((w) => w.isNotEmpty);
    return words.take(2).map((w) => w.characters.first.toUpperCase()).join();
  }

  @override
  Widget build(BuildContext context) {
    final p = payment;
    final status = switch (p.status) {
      'paid' => AppColors.moodHopeful,
      'refunded' => AppColors.programThinking,
      _ => AppColors.moodContent,
    };
    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: PressScale(
        tint: color,
        onTap: onTap,
        child: Container(
          padding: const EdgeInsets.all(12),
          decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(20)),
          child: Row(
            children: [
              SizedBox.square(
                dimension: 46,
                child: Stack(
                  children: [
                    Container(
                      width: 44,
                      height: 44,
                      alignment: Alignment.center,
                      decoration: BoxDecoration(color: color.withValues(alpha: 0.22), shape: BoxShape.circle),
                      child: p.psychologistName.isEmpty
                          ? const Icon(Icons.receipt_long_outlined, size: 20, color: AppColors.textDark)
                          : Text(_initials(p.psychologistName), style: const TextStyle(color: AppColors.textDark, fontWeight: FontWeight.w700)),
                    ),
                    Positioned(
                      right: 0,
                      bottom: 0,
                      child: Container(
                        width: 14,
                        height: 14,
                        decoration: BoxDecoration(color: status, shape: BoxShape.circle, border: Border.all(color: Colors.white, width: 2)),
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      p.psychologistName.isEmpty ? 'Session' : p.psychologistName,
                      style: const TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark),
                    ),
                    const SizedBox(height: 2),
                    Text([p.invoiceNumber, if (p.paidAt != null) DateLabels.day(p.paidAt!)].join(' · '), style: AppTextStyles.body(size: 12)),
                  ],
                ),
              ),
              const SizedBox(width: 8),
              Column(
                crossAxisAlignment: CrossAxisAlignment.end,
                children: [
                  Text(pkr(p.amountPkr), style: const TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark)),
                  const SizedBox(height: 2),
                  Text(p.statusLabel, style: AppTextStyles.body(size: 11, color: AppColors.textDark)),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _HeaderSkeleton extends StatelessWidget {
  const _HeaderSkeleton();

  @override
  Widget build(BuildContext context) => const Shimmer(
    base: Shimmer.darkBase,
    highlight: Shimmer.darkHighlight,
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        SkeletonBox(width: 80, height: 14),
        SizedBox(height: 14),
        SkeletonBox(width: 210, height: 44, radius: 12),
        SizedBox(height: 20),
        SkeletonBox(width: 240, height: 48, radius: 24),
        SizedBox(height: 24),
        SkeletonBox(height: 76, radius: 22),
      ],
    ),
  );
}
