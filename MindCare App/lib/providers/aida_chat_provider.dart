import 'package:flutter/material.dart';

import '../core/services/api_client.dart';
import '../core/services/chat_api.dart';
import 'motivation_provider.dart' show Loadable;

/// Aida chat against the backend: the notice, the open conversation, replies
/// with actions and safety, retry after a 503, SOS from a crisis reply, the
/// personality (tone) and past conversations.
class AidaChatProvider extends ChangeNotifier {
  AidaChatProvider([ChatApi? api]) : _api = api ?? ChatApi();

  final ChatApi _api;

  static const List<String> quickReplies = [
    'Help me name the feeling',
    "I don't want to journal",
    'Show me a calmer evening routine',
  ];

  static const String tooManyMessages = "You've sent a lot of messages; try again later.";

  // ----- Notice -----
  Loadable<ChatNotice> notice = const Loadable();

  bool get noticeAccepted => notice.data?.accepted == true;

  Future<void> loadNotice() async {
    notice = Loadable(data: notice.data, loading: true);
    notifyListeners();
    try {
      notice = Loadable(data: await _api.notice());
    } on ApiException catch (e) {
      notice = Loadable(error: e.message, sessionExpired: e.isSessionExpired);
    }
    notifyListeners();
  }

  void ensureNotice() {
    if (!notice.hasData && !notice.loading) loadNotice();
  }

  bool accepting = false;

  Future<ApiException?> acceptNotice() async {
    final current = notice.data;
    if (current == null) return null;
    accepting = true;
    notifyListeners();
    try {
      notice = Loadable(data: await _api.acceptNotice(current.version));
      return null;
    } on ApiException catch (e) {
      if (e.statusCode == 400) await loadNotice(); // the wording changed meanwhile
      return e;
    } finally {
      accepting = false;
      notifyListeners();
    }
  }

  // ----- Conversation -----
  ChatConversation? conversation;
  final List<ChatEntry> messages = [];
  bool typing = false;

  /// Set after a 503: the patient's message is saved but unanswered.
  String? retryDetail;

  /// The last problem to show above the input (429, conversation limit, offline…).
  String? error;
  bool sessionExpired = false;

  bool get busy => typing || retryDetail != null;

  /// Returns false when the message was not accepted, so the screen can put
  /// the text back in the input.
  Future<bool> send(String text) async {
    if (busy) return false;
    error = null;
    final mine = ChatEntry(fromUser: true, text: text, createdAt: DateTime.now());
    messages.add(mine);
    typing = true;
    notifyListeners();
    var ok = true;
    try {
      conversation ??= await _api.start();
      _take(await _api.send(conversation!.id, text));
    } on ApiException catch (e) {
      if (e.statusCode == 503) {
        retryDetail = e.message;
      } else {
        messages.remove(mine);
        ok = false;
        await _fail(e, textRejected: e.fieldErrors.containsKey('text'));
      }
    }
    typing = false;
    notifyListeners();
    return ok;
  }

  Future<void> retry() async {
    final c = conversation;
    if (c == null || retryDetail == null || typing) return;
    retryDetail = null;
    error = null;
    typing = true;
    notifyListeners();
    try {
      _take(await _api.retry(c.id));
    } on ApiException catch (e) {
      if (e.statusCode == 503) {
        retryDetail = e.message;
      } else {
        await _fail(e);
      }
    }
    typing = false;
    notifyListeners();
  }

  void _take(ChatTurn turn) {
    conversation = turn.conversation;
    messages.add(turn.reply);
  }

  Future<void> _fail(ApiException e, {bool textRejected = false}) async {
    if (e.isSessionExpired) sessionExpired = true;
    if (isNoticeRequired(e)) {
      await loadNotice();
      return;
    }
    error = e.statusCode == 429 ? tooManyMessages : e.message;
    // Ended, missing or stuck conversation: the next message starts a new one.
    if (!textRejected && (e.statusCode == 400 || e.statusCode == 404)) {
      conversation = null;
      retryDetail = null;
    }
  }

  bool ending = false;

  Future<ApiException?> endChat() async {
    final c = conversation;
    ending = true;
    notifyListeners();
    try {
      if (c != null) await _api.close(c.id);
      return null;
    } on ApiException catch (e) {
      if (e.statusCode != 400 && e.statusCode != 404) return e; // already ended is fine
      return null;
    } finally {
      _clearConversation();
      ending = false;
      notifyListeners();
    }
  }

  void _clearConversation() {
    conversation = null;
    messages.clear();
    retryDetail = null;
    error = null;
    sosResults.clear();
  }

  // ----- SOS from a crisis reply (only ever on a tap) -----
  final Map<ChatEntry, SosResult> sosResults = {};
  final Set<ChatEntry> sosSending = {};

  Future<ApiException?> pressSos(ChatEntry reply) async {
    final c = conversation;
    if (c == null || sosSending.contains(reply)) return null;
    sosSending.add(reply);
    notifyListeners();
    try {
      sosResults[reply] = await _api.sos(c.id);
      return null;
    } on ApiException catch (e) {
      return e;
    } finally {
      sosSending.remove(reply);
      notifyListeners();
    }
  }

  // ----- Personality (tone) -----
  String? tone;

  Future<ApiException?> loadTone() async {
    try {
      tone = await _api.tone();
      notifyListeners();
      return null;
    } on ApiException catch (e) {
      return e;
    }
  }

  Future<ApiException?> saveTone(String value) async {
    try {
      tone = await _api.setTone(value);
      notifyListeners();
      return null;
    } on ApiException catch (e) {
      return e;
    }
  }

  // ----- Past conversations -----
  Loadable<List<ChatConversation>> history = const Loadable();

  Future<void> loadHistory() async {
    history = Loadable(data: history.data, loading: true);
    notifyListeners();
    try {
      history = Loadable(data: await _api.conversations());
    } on ApiException catch (e) {
      history = Loadable(error: e.message, sessionExpired: e.isSessionExpired);
    }
    notifyListeners();
  }

  Future<ChatConversation> openConversation(int id) => _api.conversation(id);

  Future<ApiException?> deleteConversation(int id) async {
    try {
      await _api.delete(id);
      history = Loadable(data: [...?history.data?.where((c) => c.id != id)]);
      if (conversation?.id == id) _clearConversation();
      notifyListeners();
      return null;
    } on ApiException catch (e) {
      return e;
    }
  }

  /// Forget everything on sign-out.
  void reset() {
    _clearConversation();
    notice = const Loadable();
    history = const Loadable();
    tone = null;
    typing = false;
    sessionExpired = false;
    notifyListeners();
  }
}
