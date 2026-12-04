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

  /// Returns Stripe's page to open in the browser.
  Future<String> checkout(int sessionId) async {
    final body = await _api.post('/payments/sessions/$sessionId/checkout/', const {}) as Map<String, dynamic>;
    return body['checkout_url'] as String;
  }

  /// Asks the backend (which asks Stripe) whether the session is paid now.
  Future<String> refresh(int sessionId) async {
    final body = await _api.post('/payments/sessions/$sessionId/refresh/', const {}) as Map<String, dynamic>;
    return body['payment_status'] as String? ?? 'unpaid';
  }
}
