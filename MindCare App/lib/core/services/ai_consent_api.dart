import 'api_client.dart';

/// Whether the patient lets their data help improve the AI, and the backend's
/// own consent wording, shown as it is.
class AiTrainingConsent {
  const AiTrainingConsent({required this.consented, required this.wording});
  final bool consented;
  final String wording;

  /// Strict on purpose: a missing field must never look like "off" or hide
  /// the wording the patient is agreeing to.
  factory AiTrainingConsent.fromJson(Object? json) {
    if (json case {AiConsentApi.consentedKey: final bool consented, AiConsentApi.wordingKey: final String wording}
        when wording.trim().isNotEmpty) {
      return AiTrainingConsent(consented: consented, wording: wording);
    }
    throw const ApiException(0, 'Something went wrong. Please try again.');
  }
}

class AiConsentApi {
  AiConsentApi([ApiClient? client]) : _api = client ?? ApiClient.instance;

  final ApiClient _api;

  // shortcut: names assumed, backend 6.6 was not published when this was
  // written; check both against its serializer before merging.
  static const consentedKey = 'consented';
  static const wordingKey = 'wording';

  static const _path = '/recommendations/patient/ai-training-consent/';

  Future<AiTrainingConsent> get() async => AiTrainingConsent.fromJson(await _api.get(_path));

  Future<AiTrainingConsent> set(bool consented) async =>
      AiTrainingConsent.fromJson(await _api.put(_path, {consentedKey: consented}));
}
