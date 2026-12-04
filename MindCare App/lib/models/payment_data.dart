// Payments (6.11): Stripe test mode, whole PKR. Card details are only typed
// on Stripe's own page, never in the app.

DateTime? _date(Object? v) => v is String ? DateTime.tryParse(v)?.toLocal() : null;

/// "PKR 3,000"
String pkr(int amount) {
  final digits = amount.abs().toString();
  final grouped = digits.replaceAllMapped(RegExp(r'\B(?=(\d{3})+(?!\d))'), (_) => ',');
  return 'PKR ${amount < 0 ? '-' : ''}$grouped';
}

String refundReasonLabel(String reason) => switch (reason) {
      'service_not_provided' => "The session didn't take place",
      'payment_error' => 'Payment error',
      'complaint_upheld' => 'Complaint upheld',
      'other' => 'Other',
      _ => reason.replaceAll('_', ' '),
    };

class Payment {
  const Payment({
    required this.id,
    required this.invoiceNumber,
    required this.status,
    required this.amountPkr,
    required this.psychologistName,
    required this.patientName,
    this.paidAt,
    this.refundedAt,
    this.refundReason = '',
    this.sessionId,
    this.sessionStartsAt,
    this.sessionMinutes,
  });

  final int id;
  final String invoiceNumber;

  /// paid, refund_pending, refunded or refund_failed.
  final String status;
  final int amountPkr;
  final String psychologistName;
  final String patientName;
  final DateTime? paidAt;
  final DateTime? refundedAt;
  final String refundReason;
  final int? sessionId;
  final DateTime? sessionStartsAt;
  final int? sessionMinutes;

  /// refund_failed is shown as "in progress" too: the team retries it.
  String get statusLabel => switch (status) {
        'paid' => 'Paid',
        'refunded' => 'Refunded',
        'refund_pending' || 'refund_failed' => 'Refund in progress',
        _ => status,
      };

  factory Payment.fromJson(Map<String, dynamic> j) {
    final session = j['session'] as Map<String, dynamic>?;
    final psychologist = j['psychologist'] as Map<String, dynamic>?;
    return Payment(
      id: j['id'] as int,
      invoiceNumber: j['invoice_number'] as String? ?? '',
      status: j['status'] as String? ?? 'paid',
      amountPkr: j['amount_pkr'] as int? ?? 0,
      psychologistName: psychologist?['full_name'] as String? ?? '',
      patientName: j['patient_name'] as String? ?? '',
      paidAt: _date(j['paid_at']),
      refundedAt: _date(j['refunded_at']),
      refundReason: j['refund_reason'] as String? ?? '',
      sessionId: session?['id'] as int?,
      sessionStartsAt: _date(session?['starts_at']),
      sessionMinutes: session?['duration_minutes'] as int?,
    );
  }
}

class UnpaidSession {
  const UnpaidSession({required this.id, required this.feePkr, this.startsAt});
  final int id;
  final int feePkr;
  final DateTime? startsAt;

  factory UnpaidSession.fromJson(Map<String, dynamic> j) =>
      UnpaidSession(id: j['id'] as int, feePkr: j['fee_pkr'] as int? ?? 0, startsAt: _date(j['starts_at']));
}

/// GET payments/summary/
class PaymentSummary {
  const PaymentSummary({required this.sessionsCompleted, required this.totalPaidPkr, required this.totalRefundedPkr, required this.unpaid});
  final int sessionsCompleted;
  final int totalPaidPkr;
  final int totalRefundedPkr;
  final List<UnpaidSession> unpaid;

  factory PaymentSummary.fromJson(Map<String, dynamic> j) => PaymentSummary(
        sessionsCompleted: j['sessions_completed'] as int? ?? 0,
        totalPaidPkr: j['total_paid_pkr'] as int? ?? 0,
        totalRefundedPkr: j['total_refunded_pkr'] as int? ?? 0,
        unpaid: (j['unpaid_sessions'] as List? ?? const []).whereType<Map<String, dynamic>>().map(UnpaidSession.fromJson).toList(),
      );
}
