import 'package:flutter/material.dart';

import '../../widgets/common/page_skeletons.dart';
import '../../core/services/api_client.dart';
import '../../core/services/payments_api.dart';
import '../../core/services/share_service.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/date_labels.dart';
import '../../models/payment_data.dart';
import '../../widgets/common/primary_button.dart';
import '../../widgets/common/skeleton.dart';
import '../../widgets/payments/payment_widgets.dart';
import '../../widgets/wellness/wellness_widgets.dart' show WellnessError;

/// One payment as an invoice / receipt, with a share button.
class ReceiptScreen extends StatefulWidget {
  const ReceiptScreen({super.key, required this.paymentId, this.api});
  final int paymentId;
  final PaymentsApi? api;

  @override
  State<ReceiptScreen> createState() => _ReceiptScreenState();
}

class _ReceiptScreenState extends State<ReceiptScreen> {
  late final PaymentsApi _api = widget.api ?? PaymentsApi();
  Payment? _p;
  ApiException? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final p = await _api.payment(widget.paymentId);
      if (mounted) setState(() => _p = p);
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e);
    }
  }

  List<(String, String)> _rows(Payment p) => [
        ('Invoice', p.invoiceNumber),
        ('Status', p.statusLabel),
        ('Amount', pkr(p.amountPkr)),
        if (p.paidAt != null) ('Paid on', '${DateLabels.long(p.paidAt!)}, ${DateLabels.time(p.paidAt!)}'),
        if (p.psychologistName.isNotEmpty) ('Psychologist', p.psychologistName),
        if (p.sessionStartsAt != null) ('Session', '${DateLabels.long(p.sessionStartsAt!)}, ${DateLabels.time(p.sessionStartsAt!)}'),
        if (p.sessionMinutes != null) ('Length', '${p.sessionMinutes} minutes'),
        if (p.patientName.isNotEmpty) ('Billed to', p.patientName),
        if (p.refundedAt != null) ('Refunded on', DateLabels.long(p.refundedAt!)),
      ];

  void _share(Payment p) {
    final text = ['MindCare receipt', for (final (k, v) in _rows(p)) '$k: $v'].join('\n');
    ShareService.instance.shareText(text, subject: 'MindCare receipt ${p.invoiceNumber}');
  }

  @override
  Widget build(BuildContext context) {
    final p = _p;
    return PaymentScaffold(
      title: 'Receipt',
      header: [
        Text('MindCare, for a therapy session', style: AppTextStyles.body(size: 14, color: Colors.white.withValues(alpha: 0.8))),
        const SizedBox(height: 6),
        if (p != null)
          BigAmount(p.amountPkr, size: 48)
        else
          const Shimmer(base: Shimmer.darkBase, highlight: Shimmer.darkHighlight, child: SkeletonBox(width: 210, height: 50, radius: 12)),
      ],
      sheet: [
        if (p == null && _error != null)
          WellnessError(message: _error!.message, sessionExpired: _error!.isSessionExpired, onRetry: _load)
        else if (p == null)
          Shimmer(
            child: Column(
              children: [
                SkeletonCard(
                  radius: 24,
                  padding: 20,
                  gap: 20,
                  child: Column(
                    children: [
                      for (final w in const [120.0, 90.0, 140.0, 70.0, 110.0, 84.0])
                        Padding(
                          padding: const EdgeInsets.only(bottom: 18),
                          child: Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [const SkeletonBox(width: 74, height: 11, radius: 5), SkeletonBox(width: w, height: 11, radius: 5)]),
                        ),
                    ],
                  ),
                ),
                const SkeletonBox(height: 58, radius: 18),
              ],
            ),
          )
        else ...[
          Container(
            padding: const EdgeInsets.all(20),
            decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(24)),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                for (final (k, v) in _rows(p))
                  Padding(
                    padding: const EdgeInsets.only(bottom: 14),
                    child: Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        SizedBox(width: 110, child: Text(k, style: AppTextStyles.body(size: 13))),
                        Expanded(
                          child: Text(v, textAlign: TextAlign.end, style: AppTextStyles.body(size: 13, color: AppColors.textDark, weight: FontWeight.w600)),
                        ),
                      ],
                    ),
                  ),
                if (p.refundReason.isNotEmpty) Text('Refund reason: ${refundReasonLabel(p.refundReason)}', style: AppTextStyles.body(size: 12)),
              ],
            ),
          ),
          const SizedBox(height: 20),
          PrimaryButton(label: 'Share receipt', icon: Icons.ios_share, onPressed: () => _share(p)),
        ],
      ],
    );
  }
}
