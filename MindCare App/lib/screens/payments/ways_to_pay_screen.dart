import 'package:flutter/material.dart';

import '../../core/services/api_client.dart';
import '../../core/services/payments_api.dart';
import '../../core/theme/app_text_styles.dart';
import '../../models/payment_data.dart';
import '../../widgets/common/skeleton.dart';
import '../../widgets/payments/payment_widgets.dart';
import '../../widgets/wellness/wellness_widgets.dart' show WellnessError, WellnessMessage;

/// Every way to pay MindCare, one coloured card each.
class WaysToPayScreen extends StatefulWidget {
  const WaysToPayScreen({super.key, this.api});
  final PaymentsApi? api;

  @override
  State<WaysToPayScreen> createState() => _WaysToPayScreenState();
}

class _WaysToPayScreenState extends State<WaysToPayScreen> {
  late final PaymentsApi _api = widget.api ?? PaymentsApi();
  List<PayMethod>? _methods;
  ApiException? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final methods = await _api.methods();
      if (mounted) {
        setState(() {
          _methods = methods;
          _error = null;
        });
      }
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e);
    }
  }

  @override
  Widget build(BuildContext context) {
    final methods = _methods;
    return PaymentScaffold(
      title: 'Ways to pay',
      onRefresh: _load,
      header: [
        Text(
          'Send the session fee to any of these from your own app. Start from "Pay now" so you get the reference code first.',
          style: AppTextStyles.body(color: Colors.white.withValues(alpha: 0.85)),
        ),
      ],
      sheet: [
        if (methods == null && _error != null)
          WellnessError(message: _error!.message, sessionExpired: _error!.isSessionExpired, onRetry: _load)
        else if (methods == null)
          const Shimmer(
            child: Column(
              children: [
                SkeletonBox(height: 164, radius: 24),
                SizedBox(height: 24),
                SkeletonBox(height: 164, radius: 24),
              ],
            ),
          )
        else if (methods.isEmpty)
          const WellnessMessage(icon: Icons.credit_card_off_outlined, title: 'Not available right now', body: "Online payment isn't available right now. Please check again later.")
        else
          for (final (i, m) in methods.indexed)
            Padding(
              padding: const EdgeInsets.only(bottom: 18),
              child: PayMethodCard(method: m, color: paymentCardColors[i % paymentCardColors.length]),
            ),
      ],
    );
  }
}
