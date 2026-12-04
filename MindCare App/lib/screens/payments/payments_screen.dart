import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/services/api_client.dart';
import '../../core/services/payments_api.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/date_labels.dart';
import '../../main.dart';
import '../../models/payment_data.dart';
import '../../widgets/circles/circle_tag_card.dart' show CircleRowsSkeleton;
import '../../widgets/common/skeleton.dart';
import '../../widgets/profile/profile_widgets.dart' show ProfileTopBar;
import '../../widgets/wellness/wellness_widgets.dart' show WellnessError, WellnessMessage;
import 'receipt_screen.dart';

/// Totals, sessions to pay (Stripe's page), and the payment history.
/// A session only counts as paid when the backend says so after [_check];
/// coming back from the browser proves nothing.
class PaymentsScreen extends StatefulWidget {
  const PaymentsScreen({super.key, this.api, this.openUrl});
  final PaymentsApi? api;

  /// For tests: replaces opening Stripe's page in the browser.
  final Future<bool> Function(Uri url)? openUrl;

  @override
  State<PaymentsScreen> createState() => _PaymentsScreenState();
}

class _PaymentsScreenState extends State<PaymentsScreen> with WidgetsBindingObserver {
  late final PaymentsApi _api = widget.api ?? PaymentsApi();
  PaymentSummary? _summary;
  List<Payment>? _history;
  ApiException? _error;
  int? _paying; // session id whose checkout is being opened
  int? _waiting; // session id opened on Stripe, not confirmed yet
  bool _checking = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _load();
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed && _waiting != null) _check();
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

  void _say(String text) => ScaffoldMessenger.of(context)
    ..hideCurrentSnackBar()
    ..showSnackBar(SnackBar(content: Text(text)));

  Future<void> _pay(UnpaidSession s) async {
    setState(() => _paying = s.id);
    try {
      final url = await _api.checkout(s.id);
      final open = widget.openUrl ?? (Uri u) => launchUrl(u, mode: LaunchMode.externalApplication);
      final opened = await open(Uri.parse(url));
      if (!mounted) return;
      if (opened) {
        setState(() => _waiting = s.id);
      } else {
        _say("The payment page couldn't be opened. Try again in a few minutes.");
      }
    } on ApiException catch (e) {
      if (mounted) _say(e.message);
    } finally {
      if (mounted) setState(() => _paying = null);
    }
  }

  Future<void> _check() async {
    final id = _waiting;
    if (id == null || _checking) return;
    setState(() => _checking = true);
    try {
      final status = await _api.refresh(id);
      if (!mounted) return;
      if (status == 'paid') {
        setState(() => _waiting = null);
        _say('Payment received. Thank you.');
        await _load();
      } else {
        _say("We haven't received this payment yet. If you finished on Stripe's page, check again in a minute.");
      }
    } on ApiException catch (e) {
      if (mounted) _say(e.message);
    } finally {
      if (mounted) setState(() => _checking = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final summary = _summary;
    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: RefreshIndicator(
          color: AppColors.progressActive,
          onRefresh: _load,
          child: ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.fromLTRB(24, 8, 24, 32),
            children: [
              const ProfileTopBar(label: 'PAYMENTS'),
              const SizedBox(height: 8),
              Text('Your payments.', style: AppTextStyles.heading(size: 28)),
              const SizedBox(height: 6),
              Text("You pay for each session on Stripe's secure page. MindCare never sees your card.", style: AppTextStyles.body()),
              const SizedBox(height: 20),
              if (summary == null && _error != null)
                WellnessError(message: _error!.message, sessionExpired: _error!.isSessionExpired, onRetry: _load)
              else if (summary == null)
                const _PaymentsSkeleton()
              else
                ..._content(summary),
            ],
          ),
        ),
      ),
    );
  }

  List<Widget> _content(PaymentSummary s) {
    final history = _history ?? const <Payment>[];
    return [
      Row(
        children: [
          Expanded(child: _Total(label: 'Paid', value: pkr(s.totalPaidPkr))),
          const SizedBox(width: 10),
          Expanded(child: _Total(label: 'Refunded', value: pkr(s.totalRefundedPkr))),
          const SizedBox(width: 10),
          Expanded(child: _Total(label: 'Sessions', value: '${s.sessionsCompleted}')),
        ],
      ),
      if (_waiting != null) ...[
        const SizedBox(height: 16),
        Container(
          padding: const EdgeInsets.all(14),
          decoration: BoxDecoration(color: AppColors.infoBoxBackground, borderRadius: BorderRadius.circular(16)),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text(
                "Finished paying on Stripe's page? Check it here. A session is only paid once we've received the payment.",
                style: TextStyle(fontSize: 13, color: AppColors.infoBoxText),
              ),
              const SizedBox(height: 8),
              OutlinedButton(
                onPressed: _checking ? null : _check,
                style: OutlinedButton.styleFrom(side: const BorderSide(color: AppColors.infoBoxText)),
                child: Text(_checking ? 'Checking…' : 'Check payment', style: const TextStyle(color: AppColors.infoBoxText)),
              ),
            ],
          ),
        ),
      ],
      const SizedBox(height: 22),
      Text('TO PAY', style: AppTextStyles.label()),
      const SizedBox(height: 10),
      if (s.unpaid.isEmpty)
        Text('Nothing to pay right now.', style: AppTextStyles.body(size: 13))
      else
        for (final u in s.unpaid)
          Container(
            margin: const EdgeInsets.only(bottom: 10),
            padding: const EdgeInsets.fromLTRB(16, 12, 12, 12),
            decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(18)),
            child: Row(
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text('Session', style: TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark)),
                      if (u.startsAt != null) Text('${DateLabels.long(u.startsAt!)}, ${DateLabels.time(u.startsAt!)}', style: AppTextStyles.body(size: 12)),
                    ],
                  ),
                ),
                ElevatedButton(
                  onPressed: _paying != null ? null : () => _pay(u),
                  style: ElevatedButton.styleFrom(
                    backgroundColor: AppColors.primaryDark,
                    elevation: 0,
                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                  ),
                  child: _paying == u.id
                      ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(color: Colors.white, strokeWidth: 2))
                      : Text('Pay ${pkr(u.feePkr)}', style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w700)),
                ),
              ],
            ),
          ),
      const SizedBox(height: 22),
      Text('HISTORY', style: AppTextStyles.label()),
      const SizedBox(height: 10),
      if (history.isEmpty)
        const WellnessMessage(icon: Icons.receipt_long_outlined, title: 'No payments yet', body: 'Receipts for paid sessions appear here.')
      else
        for (final p in history)
          Padding(
            padding: const EdgeInsets.only(bottom: 10),
            child: Material(
              color: Colors.white,
              borderRadius: BorderRadius.circular(18),
              child: InkWell(
                borderRadius: BorderRadius.circular(18),
                onTap: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => MobileFrame(child: ReceiptScreen(paymentId: p.id, api: _api)))),
                child: Padding(
                  padding: const EdgeInsets.all(14),
                  child: Row(
                    children: [
                      const Icon(Icons.receipt_long_outlined, color: AppColors.textMuted),
                      const SizedBox(width: 12),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(p.psychologistName.isEmpty ? 'Session' : 'Session with ${p.psychologistName}',
                                style: const TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark)),
                            Text(
                              [p.invoiceNumber, if (p.paidAt != null) DateLabels.day(p.paidAt!)].join(' · '),
                              style: AppTextStyles.body(size: 12),
                            ),
                          ],
                        ),
                      ),
                      Column(
                        crossAxisAlignment: CrossAxisAlignment.end,
                        children: [
                          Text(pkr(p.amountPkr), style: const TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark)),
                          Text(p.statusLabel, style: AppTextStyles.body(size: 11, color: p.status == 'paid' ? AppColors.progressActive : AppColors.textLabel)),
                        ],
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
    ];
  }
}

class _Total extends StatelessWidget {
  const _Total({required this.label, required this.value});
  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(vertical: 14, horizontal: 10),
      decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(18)),
      child: Column(
        children: [
          FittedBox(child: Text(value, style: AppTextStyles.heading(size: 18))),
          const SizedBox(height: 2),
          Text(label, style: AppTextStyles.body(size: 12)),
        ],
      ),
    );
  }
}

class _PaymentsSkeleton extends StatelessWidget {
  const _PaymentsSkeleton();

  @override
  Widget build(BuildContext context) {
    return const Column(
      children: [
        Shimmer(
          child: Row(
            children: [
              Expanded(child: SkeletonBox(height: 64, radius: 18)),
              SizedBox(width: 10),
              Expanded(child: SkeletonBox(height: 64, radius: 18)),
              SizedBox(width: 10),
              Expanded(child: SkeletonBox(height: 64, radius: 18)),
            ],
          ),
        ),
        SizedBox(height: 22),
        CircleRowsSkeleton(count: 3),
      ],
    );
  }
}
