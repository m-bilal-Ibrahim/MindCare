import '../../models/payment_data.dart';
import 'api_client.dart';

/// Patient payment endpoints (/payments/).
class PaymentsApi {
  PaymentsApi([ApiClient? client]) : _api = client ?? ApiClient.instance;

  final ApiClient _api;

  Future<PaymentSummary> summary() async => PaymentSummary.fromJson(await _api.get('/payments/summary/') as Map<String, dynamic>);

  /// Paid and refunded payments, newest first (never unpaid attempts).
  Future<List<Payment>> history() async {
    final map = await _api.get('/payments/', query: {'page_size': '50'}) as Map<String, dynamic>;
    return (map['results'] as List? ?? const []).whereType<Map<String, dynamic>>().map(Payment.fromJson).toList();
  }

  Future<Payment> payment(int id) async => Payment.fromJson(await _api.get('/payments/$id/') as Map<String, dynamic>);

  /// Where to send a payment; empty while payments are switched off.
  Future<List<PayMethod>> methods() async {
    final map = await _api.get('/payments/instructions/') as Map<String, dynamic>;
    if (map['enabled'] != true) return const [];
    return (map['methods'] as List? ?? const []).whereType<Map<String, dynamic>>().map(PayMethod.fromJson).toList();
  }

  /// Opens (or returns the already open) manual payment for a session.
  Future<ManualPayment> startManual(int sessionId) async =>
      ManualPayment.fromJson(await _api.post('/payments/sessions/$sessionId/manual/', const {}) as Map<String, dynamic>);

  /// Sends the transfer screenshot; uploading again replaces it.
  Future<ManualPayment> uploadProof(int paymentId, List<int> bytes, String filename) async =>
      ManualPayment.fromJson(await _api.postFile('/payments/$paymentId/proof/', field: 'proof', bytes: bytes, filename: filename) as Map<String, dynamic>);
}
