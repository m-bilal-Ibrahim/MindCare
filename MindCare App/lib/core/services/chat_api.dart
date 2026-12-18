import 'api_client.dart';

/// Aida chat (backend handoff: ai-chat.md). Aida is an AI, never a psychologist.
class ChatApi {
  ChatApi([ApiClient? client]) : _api = client ?? ApiClient.instance;

  final ApiClient _api;

  Future<ChatNotice> notice() async => ChatNotice.fromJson(await _api.get('/chat/notice/') as Map<String, dynamic>);

  Future<ChatNotice> acceptNotice(String version) async =>
      ChatNotice.fromJson(await _api.post('/chat/notice/', {'version': version}) as Map<String, dynamic>);

  /// gentle, direct, playful or analytical.
  Future<String> tone() async => (await _api.get('/chat/preferences/') as Map<String, dynamic>)['tone'] as String;

  Future<String> setTone(String tone) async =>
      (await _api.put('/chat/preferences/', {'tone': tone}) as Map<String, dynamic>)['tone'] as String;

  /// Starts a conversation; the backend closes the open one.
  Future<ChatConversation> start() async => ChatConversation.fromJson(await _api.post('/chat/conversations/', const {}) as Map<String, dynamic>);

  Future<void> close(int id) => _api.post('/chat/conversations/$id/close/', const {});

  // shortcut: first page only (newest first); add paging if people keep many chats.
  Future<List<ChatConversation>> conversations() async {
    final body = await _api.get('/chat/conversations/');
    final list = body is Map<String, dynamic> ? body['results'] as List? ?? const [] : body as List;
    return list.whereType<Map<String, dynamic>>().map(ChatConversation.fromJson).toList();
  }

  Future<ChatConversation> conversation(int id) async =>
      ChatConversation.fromJson(await _api.get('/chat/conversations/$id/') as Map<String, dynamic>);

  Future<void> delete(int id) => _api.delete('/chat/conversations/$id/');

  /// Can take up to a minute while the AI wakes up.
  Future<ChatTurn> send(int id, String text) async =>
      ChatTurn.fromJson(await _api.post('/chat/conversations/$id/messages/', {'text': text}) as Map<String, dynamic>);

  /// After a 503: answers the message that is already saved. Never resend it.
  Future<ChatTurn> retry(int id) async => ChatTurn.fromJson(await _api.post('/chat/conversations/$id/retry/', const {}) as Map<String, dynamic>);

  /// Same as pressing SOS anywhere else. Only ever called from a tap.
  Future<SosResult> sos(int id) async => SosResult.fromJson(await _api.post('/chat/conversations/$id/sos/', const {}) as Map<String, dynamic>);
}

bool isNoticeRequired(ApiException e) => e.statusCode == 409 && e.fieldErrors['code'] == 'notice_required';

class ChatNotice {
  const ChatNotice({required this.version, required this.text, required this.accepted});

  factory ChatNotice.fromJson(Map<String, dynamic> j) =>
      ChatNotice(version: j['version'].toString(), text: j['text'] as String? ?? '', accepted: j['accepted'] == true);

  final String version;
  final String text;
  final bool accepted;
}

class ChatConversation {
  const ChatConversation({required this.id, required this.isOpen, required this.messageCount, this.createdAt, this.messages = const []});

  factory ChatConversation.fromJson(Map<String, dynamic> j) => ChatConversation(
        id: j['id'] as int,
        isOpen: j['status'] == 'open',
        messageCount: j['message_count'] as int? ?? 0,
        createdAt: DateTime.tryParse(j['created_at'] as String? ?? '')?.toLocal(),
        messages: (j['messages'] as List? ?? const []).whereType<Map<String, dynamic>>().map(ChatEntry.fromJson).toList(),
      );

  final int id;
  final bool isOpen;
  final int messageCount;
  final DateTime? createdAt;
  final List<ChatEntry> messages;
}

enum ChatSafety { none, concern, crisis }

/// One message in the chat, from the patient or from Aida.
class ChatEntry {
  const ChatEntry({
    required this.fromUser,
    required this.text,
    this.id,
    this.safety = ChatSafety.none,
    this.actions = const [],
    this.emergency,
    this.createdAt,
  });

  factory ChatEntry.fromJson(Map<String, dynamic> j, {EmergencyResources? emergency}) => ChatEntry(
        id: j['id'] as int?,
        fromUser: j['role'] == 'user',
        text: j['text'] as String? ?? '',
        safety: ChatSafety.values.where((s) => s.name == j['safety']).firstOrNull ?? ChatSafety.none,
        actions: (j['actions'] as List? ?? const []).whereType<Map<String, dynamic>>().map(ChatAction.fromJson).whereType<ChatAction>().toList(),
        emergency: emergency,
        createdAt: DateTime.tryParse(j['created_at'] as String? ?? '')?.toLocal(),
      );

  final int? id;
  final bool fromUser;
  final String text;
  final ChatSafety safety;
  final List<ChatAction> actions;

  /// Only on a crisis reply: the SOS resources to show inside the chat.
  final EmergencyResources? emergency;
  final DateTime? createdAt;
}

/// The answer to sending (or retrying) a message.
class ChatTurn {
  const ChatTurn({required this.conversation, required this.reply});

  factory ChatTurn.fromJson(Map<String, dynamic> j) {
    final e = j['emergency'];
    return ChatTurn(
      conversation: ChatConversation.fromJson(j['conversation'] as Map<String, dynamic>),
      reply: ChatEntry.fromJson(j['message'] as Map<String, dynamic>, emergency: e is Map<String, dynamic> ? EmergencyResources.fromJson(e) : null),
    );
  }

  final ChatConversation conversation;
  final ChatEntry reply;
}

enum ChatActionType { wellness, messagePsychologist, findPsychologist, checkIn, journal, sos }

class ChatAction {
  const ChatAction({required this.type, required this.label, this.category, this.note, this.items = const [], this.relationshipId});

  static const _types = {
    'wellness': ChatActionType.wellness,
    'message_psychologist': ChatActionType.messagePsychologist,
    'find_psychologist': ChatActionType.findPsychologist,
    'check_in': ChatActionType.checkIn,
    'journal': ChatActionType.journal,
    'sos': ChatActionType.sos,
  };

  /// Unknown types are dropped rather than shown as dead buttons.
  static ChatAction? fromJson(Map<String, dynamic> j) {
    final type = _types[j['type']];
    if (type == null) return null;
    return ChatAction(
      type: type,
      label: j['label'] as String? ?? '',
      category: j['category'] as String?,
      note: j['note'] as String?,
      relationshipId: j['relationship_id'] as int?,
      items: (j['items'] as List? ?? const [])
          .whereType<Map<String, dynamic>>()
          .map((i) => (id: i['id'] as int, title: i['title'] as String? ?? ''))
          .toList(),
    );
  }

  final ChatActionType type;
  final String label;
  final String? category;
  final String? note;
  final List<({int id, String title})> items;
  final int? relationshipId;
}

/// What GET /emergency/resources/ returns. Every list may be empty.
class EmergencyResources {
  const EmergencyResources({required this.message, this.helplines = const [], this.hospitals = const [], this.ngos = const [], this.psychologistName});

  factory EmergencyResources.fromJson(Map<String, dynamic> j) {
    List<Map<String, dynamic>> list(String key) => (j[key] as List? ?? const []).whereType<Map<String, dynamic>>().toList();
    final psychologist = j['psychologist'];
    return EmergencyResources(
      message: j['message'] as String? ?? 'If you are in immediate danger, call your local emergency number now.',
      helplines: [for (final h in list('helplines')) (name: h['name'] as String? ?? '', number: h['number'] as String? ?? '', detail: h['description'] as String? ?? '')],
      hospitals: [for (final h in list('hospitals')) (name: h['name'] as String? ?? '', number: h['phone'] as String? ?? '', detail: [h['address'], h['city']].whereType<String>().where((s) => s.isNotEmpty).join(', '))],
      ngos: [for (final n in list('ngos')) (name: n['organization_name'] as String? ?? '', number: n['official_phone'] as String? ?? '', detail: n['website'] as String? ?? '')],
      psychologistName: psychologist is Map<String, dynamic> ? psychologist['full_name'] as String? : null,
    );
  }

  final String message;
  final List<({String name, String number, String detail})> helplines;
  final List<({String name, String number, String detail})> hospitals;
  final List<({String name, String number, String detail})> ngos;
  final String? psychologistName;
}

class SosResult {
  const SosResult({required this.resources, required this.recorded, this.contactsNotified = 0, this.psychologistNotified = false});

  factory SosResult.fromJson(Map<String, dynamic> j) {
    final alert = j['alert'];
    return SosResult(
      resources: EmergencyResources.fromJson(j),
      recorded: alert is Map<String, dynamic>,
      contactsNotified: alert is Map<String, dynamic> ? alert['contacts_notified'] as int? ?? 0 : 0,
      psychologistNotified: alert is Map<String, dynamic> && alert['psychologist_notified'] == true,
    );
  }

  final EmergencyResources resources;
  final bool recorded;
  final int contactsNotified;
  final bool psychologistNotified;
}
