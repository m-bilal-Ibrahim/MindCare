import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../messaging/conversation_screen.dart';
import '../../providers/therapy_provider.dart';
import '../../core/services/api_client.dart';
import '../../core/services/chat_api.dart';
import '../../core/services/voice_input_service.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/validators.dart';
import '../../main.dart';
import '../../models/wellness_data.dart';
import '../../providers/aida_chat_provider.dart';
import '../../providers/user_session_provider.dart';
import '../../widgets/chat/aida_chat_widgets.dart';
import '../../widgets/chat/chat_bubble.dart';
import '../../widgets/chat/quick_reply_row.dart';
import '../../widgets/common/skeleton.dart';
import '../../widgets/motion/motion.dart';
import '../care/browse_therapists_screen.dart';
import '../premium/journal_screen.dart';
import '../sos/sos_screen.dart';
import '../wellness/wellness_detail_screen.dart';
import '../wellness/wellness_library_screen.dart';
import 'aida_history_screen.dart';

class AidaChatScreen extends StatefulWidget {
  const AidaChatScreen({super.key});

  @override
  State<AidaChatScreen> createState() => _AidaChatScreenState();
}

class _AidaChatScreenState extends State<AidaChatScreen> {
  final _controller = TextEditingController();
  final _scrollController = ScrollController();

  bool _isListening = false;
  bool _micUnavailable = false;
  String _textBeforeListening = '';
  String? _inputError;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) context.read<AidaChatProvider>().ensureNotice();
    });
  }

  @override
  void dispose() {
    _controller.dispose();
    _scrollController.dispose();
    if (_isListening) VoiceInputService.instance.cancelListening();
    super.dispose();
  }

  void _scrollToBottom() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scrollController.hasClients) {
        _scrollController.animateTo(_scrollController.position.maxScrollExtent, duration: const Duration(milliseconds: 250), curve: Curves.easeOut);
      }
    });
  }

  void _onChanged(String value) {
    final error = value.trim().isEmpty ? null : Validators.chatMessage(value);
    if (error != _inputError) setState(() => _inputError = error);
  }

  Future<void> _send([String? preset]) async {
    final chat = context.read<AidaChatProvider>();
    final raw = preset ?? _controller.text;
    if (raw.trim().isEmpty || chat.busy) return;
    final error = Validators.chatMessage(raw);
    if (error != null) {
      setState(() => _inputError = error);
      return;
    }
    if (_isListening) _stopListening(clearIfEmpty: false);
    final text = Validators.normalizeMultiline(raw);
    if (preset == null) _controller.clear();
    setState(() => _inputError = null);
    _scrollToBottom();
    final ok = await chat.send(text);
    if (!mounted) return;
    if (!ok && preset == null && _controller.text.isEmpty) _controller.text = text;
    if (chat.sessionExpired) _signInAgain();
    _scrollToBottom();
  }

  void _signInAgain() => Navigator.of(context).pushNamedAndRemoveUntil('/welcome', (_) => false);

  void _open(Widget screen) => Navigator.of(context).push(MaterialPageRoute(builder: (_) => MobileFrame(child: screen)));

  void _snack(String text) => ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(text)));

  void _onAction(ChatAction action, int? itemId) {
    switch (action.type) {
      case ChatActionType.wellness:
        _open(itemId != null ? WellnessDetailScreen(id: itemId) : WellnessLibraryScreen(initialCategory: WellnessCategory.fromApi(action.category)));
      case ChatActionType.messagePsychologist:
        _messagePsychologist();
      case ChatActionType.findPsychologist:
        _open(const BrowseTherapistsScreen());
      case ChatActionType.checkIn:
        Navigator.of(context).pop(); // the check-in is on Home, right behind this chat
      case ChatActionType.journal:
        _open(const JournalScreen());
      case ChatActionType.sos:
        _open(const SosScreen());
    }
  }

  Future<void> _messagePsychologist() async {
    final therapy = context.read<TherapyProvider>();
    try {
      await therapy.loadConversations();
    } on ApiException catch (e) {
      if (!mounted) return;
      return e.isSessionExpired ? _signInAgain() : _snack(e.message);
    }
    if (!mounted) return;
    final chat = therapy.conversations.where((c) => c['can_send'] == true).firstOrNull;
    if (chat == null) return _snack('You can message a psychologist once one accepts your request.');
    _open(ConversationScreen(id: chat['id'] as int));
  }

  Future<void> _pressSos(ChatEntry reply) async {
    final error = await context.read<AidaChatProvider>().pressSos(reply);
    if (!mounted || error == null) return;
    if (error.isSessionExpired) return _signInAgain();
    _snack('${error.message} Call one of the numbers below now.');
  }

  Future<void> _accept() async {
    final error = await context.read<AidaChatProvider>().acceptNotice();
    if (!mounted || error == null) return;
    if (error.isSessionExpired) return _signInAgain();
    _snack(error.message);
  }

  Future<void> _endChat() async {
    final error = await context.read<AidaChatProvider>().endChat();
    if (!mounted) return;
    if (error?.isSessionExpired == true) return _signInAgain();
    _snack(error == null ? 'Chat ended. You can find it in your past chats for 30 days.' : error.message);
  }

  Future<void> _toggleListening() async {
    if (_micUnavailable) {
      _snack("Microphone isn't available — check your browser/site permissions.");
      return;
    }
    if (_isListening) {
      _stopListening(clearIfEmpty: false);
      return;
    }

    _textBeforeListening = _controller.text;
    final started = await VoiceInputService.instance.startListening(
      onResult: (text, isFinal) {
        if (!mounted) return;
        final combined = _textBeforeListening.isEmpty ? text : '$_textBeforeListening $text';
        setState(() {
          _controller.text = combined;
          _controller.selection = TextSelection.collapsed(offset: _controller.text.length);
        });
        _onChanged(combined);
        if (isFinal) setState(() => _isListening = false);
      },
    );
    if (!mounted) return;
    if (!started) {
      setState(() => _micUnavailable = true);
      _snack("Microphone isn't available — check your browser/site permissions.");
      return;
    }
    setState(() => _isListening = true);
  }

  void _stopListening({required bool clearIfEmpty}) {
    VoiceInputService.instance.stopListening();
    if (!mounted) return;
    setState(() => _isListening = false);
    if (clearIfEmpty && _controller.text.trim().isEmpty) _controller.clear();
  }

  @override
  Widget build(BuildContext context) {
    final chat = context.watch<AidaChatProvider>();
    final firstName = context.watch<UserSessionProvider>().firstName;
    final notice = chat.notice;
    final ready = chat.noticeAccepted;
    if (ready) _scrollToBottom();

    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        bottom: false,
        child: Column(
          children: [
            _header(chat),
            Expanded(
              child: ListView(
                controller: _scrollController,
                padding: const EdgeInsets.fromLTRB(16, 8, 16, 8),
                children: [
                  if (notice.data == null && notice.error != null)
                    _NoticeError(message: notice.error!, sessionExpired: notice.sessionExpired, onRetry: chat.loadNotice, onSignIn: _signInAgain)
                  else if (notice.data == null)
                    const Shimmer(child: SkeletonBox(height: 220, radius: 22))
                  else if (!ready)
                    Reveal(
                      child: ChatNoticeCard(notice: notice.data!, accepting: chat.accepting, onAccept: _accept),
                    )
                  else ...[
                    if (chat.messages.isEmpty) _AidaIntro(firstName: firstName),
                    for (final m in chat.messages) ..._entry(chat, m),
                    if (chat.typing)
                      const Reveal(
                        distance: 10,
                        child: Align(
                          alignment: Alignment.centerLeft,
                          child: Padding(
                            padding: EdgeInsets.only(bottom: 14),
                            child: Row(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                TypingDots(),
                                SizedBox(width: 10),
                                Text(
                                  'Aida is typing…',
                                  style: TextStyle(color: AppColors.textMuted, fontStyle: FontStyle.italic),
                                ),
                              ],
                            ),
                          ),
                        ),
                      ),
                    if (chat.retryDetail != null)
                      Reveal(
                        child: _RetryCard(detail: chat.retryDetail!, onRetry: chat.retry),
                      ),
                    if (chat.error != null)
                      Padding(
                        padding: const EdgeInsets.only(bottom: 12),
                        child: Text(
                          chat.error!,
                          textAlign: TextAlign.center,
                          style: AppTextStyles.body(size: 13, color: AppColors.sos),
                        ),
                      ),
                  ],
                ],
              ),
            ),
            if (ready) ..._composer(chat),
          ],
        ),
      ),
    );
  }

  List<Widget> _entry(AidaChatProvider chat, ChatEntry m) => [
    ChatBubble(key: ObjectKey(m), text: m.text, isUser: m.fromUser),
    if (!m.fromUser && m.safety == ChatSafety.concern) Reveal(index: 2, child: ChatConcernCard(onSos: () => _open(const SosScreen()))),
    if (!m.fromUser && m.safety == ChatSafety.crisis && m.emergency != null)
      Reveal(
        index: 2,
        child: ChatEmergencyCard(resources: m.emergency!, sending: chat.sosSending.contains(m), result: chat.sosResults[m], onPressSos: () => _pressSos(m)),
      ),
    if (!m.fromUser && m.actions.isNotEmpty)
      Reveal(
        index: 3,
        child: ChatActionButtons(actions: m.actions, onAction: _onAction),
      ),
  ];

  Widget _avatar() => Container(
    width: 40,
    height: 40,
    decoration: const BoxDecoration(
      shape: BoxShape.circle,
      gradient: LinearGradient(begin: Alignment.topLeft, end: Alignment.bottomRight, colors: [Color(0xFFF9A749), Color(0xFFE86C1F)]),
    ),
    child: const Icon(Icons.auto_awesome, color: Colors.white, size: 18),
  );

  Widget _header(AidaChatProvider chat) => Padding(
    padding: const EdgeInsets.fromLTRB(8, 8, 12, 8),
    child: Row(
      children: [
        IconButton(
          onPressed: () => Navigator.of(context).maybePop(),
          icon: const Icon(Icons.chevron_left, color: AppColors.textDark),
        ),
        // Aida's avatar breathes; while she is writing, rings ripple out of it.
        SizedBox(
          width: 40,
          height: 40,
          child: OverflowBox(
            maxWidth: 60,
            maxHeight: 60,
            child: chat.typing
                ? RippleRings(size: 60, color: const Color(0xFFF28531), period: const Duration(milliseconds: 1800), child: _avatar())
                : SizedBox(
                    width: 84,
                    height: 84,
                    child: Center(
                      child: BreathingGlow(color: const Color(0xFFF28531), child: _avatar()),
                    ),
                  ),
          ),
        ),
        const SizedBox(width: 10),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text('Aida', style: AppTextStyles.heading(size: 18)),
              Text('AI assistant', style: AppTextStyles.body(size: 11)),
            ],
          ),
        ),
        IconButton(
          tooltip: 'Past chats',
          onPressed: () => _open(const AidaHistoryScreen()),
          icon: const Icon(Icons.history, color: AppColors.textDark),
        ),
        TextButton(
          onPressed: () => _open(const SosScreen()),
          style: TextButton.styleFrom(
            backgroundColor: AppColors.sos,
            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
            padding: const EdgeInsets.symmetric(horizontal: 14),
            minimumSize: const Size(0, 36),
          ),
          child: const Text(
            'SOS',
            style: TextStyle(color: Colors.white, fontWeight: FontWeight.w700, fontSize: 12),
          ),
        ),
        if (chat.conversation != null) ...[
          const SizedBox(width: 6),
          OutlinedButton(
            onPressed: chat.ending || chat.typing ? null : _endChat,
            style: OutlinedButton.styleFrom(
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
              side: const BorderSide(color: AppColors.border),
              padding: const EdgeInsets.symmetric(horizontal: 12),
              minimumSize: const Size(0, 36),
            ),
            child: const Text('End chat', style: TextStyle(color: AppColors.textDark, fontSize: 12)),
          ),
        ],
      ],
    ),
  );

  List<Widget> _composer(AidaChatProvider chat) => [
    if (_isListening)
      Padding(
        padding: const EdgeInsets.fromLTRB(16, 0, 16, 8),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Container(
              width: 8,
              height: 8,
              decoration: const BoxDecoration(color: AppColors.sos, shape: BoxShape.circle),
            ),
            const SizedBox(width: 8),
            Text('Listening… tap the mic to stop', style: AppTextStyles.body(size: 12)),
          ],
        ),
      ),
    if (chat.messages.isEmpty)
      Padding(
        padding: const EdgeInsets.fromLTRB(16, 0, 16, 10),
        child: QuickReplyRow(suggestions: AidaChatProvider.quickReplies, onTap: _send),
      ),
    Padding(
      padding: const EdgeInsets.fromLTRB(20, 0, 20, 6),
      child: Text('Aida is an AI, not a psychologist. In an emergency, use SOS.', textAlign: TextAlign.center, style: AppTextStyles.body(size: 11)),
    ),
    Padding(
      padding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            padding: const EdgeInsets.only(left: 18, right: 4),
            decoration: BoxDecoration(
              color: Colors.white,
              borderRadius: BorderRadius.circular(30),
              border: _isListening
                  ? Border.all(color: AppColors.sos, width: 1.4)
                  : _inputError != null
                  ? Border.all(color: AppColors.sos)
                  : null,
            ),
            child: Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: _controller,
                    enabled: !chat.busy,
                    minLines: 1,
                    maxLines: 4,
                    textInputAction: TextInputAction.send,
                    onChanged: _onChanged,
                    onSubmitted: (_) => _send(),
                    decoration: InputDecoration(
                      border: InputBorder.none,
                      enabledBorder: InputBorder.none,
                      focusedBorder: InputBorder.none,
                      disabledBorder: InputBorder.none,
                      filled: false,
                      contentPadding: const EdgeInsets.symmetric(vertical: 16),
                      hintText: _isListening ? 'Listening…' : "Tell me what's on your mind...",
                    ),
                  ),
                ),
                IconButton(
                  tooltip: 'Speak',
                  onPressed: chat.busy ? null : _toggleListening,
                  icon: Icon(
                    _isListening ? Icons.mic : Icons.mic_none_outlined,
                    color: _isListening ? AppColors.sos : (_micUnavailable ? AppColors.border : AppColors.textMuted),
                  ),
                ),
                IconButton(
                  tooltip: 'Send',
                  onPressed: chat.busy ? null : _send,
                  icon: const Icon(Icons.arrow_upward, color: AppColors.primaryDark),
                ),
              ],
            ),
          ),
          if (_inputError != null)
            Padding(
              padding: const EdgeInsets.fromLTRB(18, 6, 18, 0),
              child: Text(_inputError!, style: const TextStyle(color: AppColors.sos, fontSize: 12)),
            ),
        ],
      ),
    ),
  ];
}

/// Shown before the first message.
class _AidaIntro extends StatelessWidget {
  const _AidaIntro({required this.firstName});
  final String firstName;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(8, 24, 8, 16),
      child: Column(
        children: [
          // Aida's orb: floating, rippling, with small lights circling it.
          FloatBob(
            distance: 5,
            child: SizedBox(
              width: 150,
              height: 150,
              child: OrbitDots(
                radius: 62,
                colors: const [Color(0xFFF28531), AppColors.dailyBright, AppColors.progressActive],
                child: RippleRings(
                  size: 150,
                  color: const Color(0xFFF28531).withValues(alpha: 0.45),
                  child: BreathingGlow(
                    color: const Color(0xFFF28531),
                    child: Container(
                      width: 68,
                      height: 68,
                      decoration: const BoxDecoration(
                        shape: BoxShape.circle,
                        gradient: LinearGradient(begin: Alignment.topLeft, end: Alignment.bottomRight, colors: [Color(0xFFF9A749), Color(0xFFDB6219)]),
                      ),
                      child: const Icon(Icons.auto_awesome, color: Colors.white, size: 28),
                    ),
                  ),
                ),
              ),
            ),
          ),
          const SizedBox(height: 10),
          Reveal(
            index: 1,
            child: Text('Hi $firstName, I\'m Aida.', textAlign: TextAlign.center, style: AppTextStyles.heading(size: 22)),
          ),
          const SizedBox(height: 8),
          Reveal(
            index: 2,
            child: Text(
              "Tell me what's on your mind. I'll listen, and help you find a small next step.",
              textAlign: TextAlign.center,
              style: AppTextStyles.body(size: 14),
            ),
          ),
        ],
      ),
    );
  }
}

/// After a 503: the message is saved; "Try again" asks for the answer again.
class _RetryCard extends StatelessWidget {
  const _RetryCard({required this.detail, required this.onRetry});
  final String detail;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    return Container(
      margin: const EdgeInsets.only(bottom: 14),
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(color: AppColors.cardBackground, borderRadius: BorderRadius.circular(18)),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(detail, style: AppTextStyles.body(size: 13, color: AppColors.textDark)),
          const SizedBox(height: 8),
          OutlinedButton(
            onPressed: onRetry,
            style: OutlinedButton.styleFrom(
              side: const BorderSide(color: AppColors.border),
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
            ),
            child: const Text('Try again', style: TextStyle(color: AppColors.textDark)),
          ),
        ],
      ),
    );
  }
}

class _NoticeError extends StatelessWidget {
  const _NoticeError({required this.message, required this.sessionExpired, required this.onRetry, required this.onSignIn});
  final String message;
  final bool sessionExpired;
  final VoidCallback onRetry;
  final VoidCallback onSignIn;

  @override
  Widget build(BuildContext context) {
    return Container(
      margin: const EdgeInsets.only(top: 16),
      padding: const EdgeInsets.all(22),
      decoration: BoxDecoration(color: AppColors.cardBackground, borderRadius: BorderRadius.circular(22)),
      child: Column(
        children: [
          Icon(sessionExpired ? Icons.lock_outline : Icons.cloud_off_outlined, color: AppColors.textMuted, size: 28),
          const SizedBox(height: 10),
          Text(sessionExpired ? 'Please sign in again' : "Couldn't reach Aida", style: AppTextStyles.heading(size: 20)),
          const SizedBox(height: 6),
          Text(message, textAlign: TextAlign.center, style: AppTextStyles.body(size: 13)),
          const SizedBox(height: 14),
          OutlinedButton(
            onPressed: sessionExpired ? onSignIn : onRetry,
            child: Text(sessionExpired ? 'Sign in' : 'Try again', style: const TextStyle(color: AppColors.textDark)),
          ),
        ],
      ),
    );
  }
}
