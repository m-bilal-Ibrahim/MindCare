// Payments (6.11), whole PKR. Patients pay outside the app (JazzCash, Raast,
// bank transfer), upload a screenshot, and an admin confirms it.

DateTime? _date(Object? v) => v is String ? DateTime.tryParse(v)?.toLocal() : null;

/// "PKR 3,000"
String pkr(int amount) {
  final digits = amount.abs().toString();
  final grouped = digits.replaceAllMapped(RegExp(r'\B(?=(\d{3})+(?!\d))'), (_) => ',');
  return 'PKR ${amount < 0 ? '-' : ''}$grouped';
}

/// Why an admin sent a screenshot back, in plain words.
String rejectionReasonLabel(String reason) => switch (reason) {
      'amount_not_received' => "We couldn't find this payment in our account yet.",
      'wrong_amount' => "The amount sent doesn't match the session fee.",
      'unreadable_proof' => "We couldn't read the screenshot. Please upload a clearer one.",
      'wrong_reference' => "The reference code on the transfer doesn't match.",
      _ => 'The payment could not be confirmed. Please check the details and upload again.',
    };

/// One way to pay: JazzCash, Raast or a bank account.
class PayMethod {
  const PayMethod({required this.id, this.kind = '', required this.kindLabel, required this.accountTitle, required this.accountNumber, this.qrUrl, this.isDemo = false});
  final int id;

  /// jazzcash, easypaisa, nayapay, raast or bank_transfer: picks the icon.
  final String kind;
  final String kindLabel;
  final String accountTitle;
  final String accountNumber;

  /// Signed link valid for 5 minutes; may be null.
  final String? qrUrl;
  final bool isDemo;

  factory PayMethod.fromJson(Map<String, dynamic> j) => PayMethod(
        id: j['id'] as int,
        kind: j['kind'] as String? ?? '',
        kindLabel: j['kind_label'] as String? ?? j['kind'] as String? ?? '',
        accountTitle: j['account_title'] as String? ?? '',
        accountNumber: j['account_number'] as String? ?? '',
        qrUrl: j['qr_url'] as String?,
        isDemo: j['is_demo'] as bool? ?? false,
      );
}

/// The open manual payment for a session (POST sessions/{id}/manual/).
class ManualPayment {
  const ManualPayment({
    required this.id,
    required this.referenceCode,
    required this.amountPkr,
    required this.status,
    required this.methods,
    this.discountPkr = 0,
    this.rejectionReason = '',
  });

  final int id;

  /// Goes on the transfer; it becomes the invoice number.
  final String referenceCode;
  final int amountPkr;
  final int discountPkr;

  /// pending (pay and upload), awaiting_confirmation, or paid.
  final String status;

  /// Set when an admin sent the screenshot back (status is pending again).
  final String rejectionReason;
  final List<PayMethod> methods;

  bool get isWaiting => status == 'awaiting_confirmation';
  bool get isPaid => status == 'paid';
  bool get wasRejected => status == 'pending' && rejectionReason.isNotEmpty;

  factory ManualPayment.fromJson(Map<String, dynamic> j) => ManualPayment(
        id: j['payment_id'] as int,
        referenceCode: j['reference_code'] as String? ?? '',
        amountPkr: j['amount_pkr'] as int? ?? 0,
        discountPkr: j['discount_pkr'] as int? ?? 0,
        status: j['status'] as String? ?? 'pending',
        rejectionReason: j['rejection_reason'] as String? ?? '',
        methods: (j['methods'] as List? ?? const []).whereType<Map<String, dynamic>>().map(PayMethod.fromJson).toList(),
      );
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
