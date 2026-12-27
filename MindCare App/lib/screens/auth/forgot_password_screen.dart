import 'dart:async';

import 'package:flutter/material.dart';

import '../../core/security/secure_storage_service.dart';
import '../../core/services/auth_api.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/validators.dart';
import '../../widgets/auth/otp_input.dart';
import '../../widgets/common/primary_button.dart';
import '../../widgets/motion/motion.dart';

/// Reset by emailed code: first the email, then the 6 digits with a new
/// password (backend handoff: password-reset-email.md).
class ForgotPasswordScreen extends StatefulWidget {
  const ForgotPasswordScreen({super.key});

  @override
  State<ForgotPasswordScreen> createState() => _ForgotPasswordScreenState();
}

class _ForgotPasswordScreenState extends State<ForgotPasswordScreen> {
  // One form per step, so step 2 doesn't open with "please enter" errors.
  final _emailForm = GlobalKey<FormState>();
  final _codeForm = GlobalKey<FormState>();
  GlobalKey<FormState> get _formKey => _sentTo == null ? _emailForm : _codeForm;
  final _email = TextEditingController();
  final _code = TextEditingController();
  final _password = TextEditingController();
  final _confirm = TextEditingController();

  /// The email the code was asked for; null on the first step.
  String? _sentTo;
  String _sentMessage = '';
  bool _busy = false;
  bool _obscure = true;
  int _shake = 0;
  int _resendIn = 0;
  Timer? _resendTimer;
  Map<String, String> _errors = const {};

  @override
  void dispose() {
    _resendTimer?.cancel();
    for (final c in [_email, _code, _password, _confirm]) {
      c.dispose();
    }
    super.dispose();
  }

  void _clearError(String field) {
    if (_errors.containsKey(field)) setState(() => _errors = Map.of(_errors)..remove(field));
  }

  void _show(AuthException e, Set<String> visibleFields) {
    setState(() => _errors = e.fieldErrors);
    if (!e.fieldErrors.keys.any(visibleFields.contains)) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.fieldErrors.isEmpty ? e.message : e.fieldErrors.values.first)));
    }
  }

  Future<void> _sendCode() async {
    if (_busy) return;
    if (_sentTo == null && !_formKey.currentState!.validate()) return;
    final email = _sentTo ?? _email.text.trim();
    setState(() {
      _busy = true;
      _errors = const {};
    });
    try {
      final message = await AuthApi.instance.requestPasswordReset(email);
      if (!mounted) return;
      setState(() {
        _sentTo = email;
        _sentMessage = message;
        _code.clear();
        _resendIn = 60;
      });
      _resendTimer?.cancel();
      _resendTimer = Timer.periodic(const Duration(seconds: 1), (t) {
        if (_resendIn <= 1) t.cancel();
        setState(() => _resendIn--);
      });
    } on AuthException catch (e) {
      if (mounted) _show(e, {if (_sentTo == null) 'email'});
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _save() async {
    if (_busy) return;
    final codeReady = _code.text.length == OtpInput.length;
    final passwordsOk = _formKey.currentState!.validate();
    if (!codeReady) {
      setState(() {
        _errors = {..._errors, 'code': 'Enter the 6-digit code from the email.'};
        _shake++;
      });
    }
    if (!codeReady || !passwordsOk) return;
    setState(() {
      _busy = true;
      _errors = const {};
    });
    final navigator = Navigator.of(context);
    final messenger = ScaffoldMessenger.of(context);
    try {
      await AuthApi.instance.confirmPasswordReset(email: _sentTo!, code: _code.text, newPassword: _password.text);
    } on AuthException catch (e) {
      if (!mounted) return;
      setState(() {
        _busy = false;
        if (e.fieldErrors.containsKey('code')) {
          _code.clear();
          _shake++;
        }
      });
      _show(e, const {'code', 'new_password'});
      return;
    }
    // The backend signed every device out, this one included.
    await SecureStorageService.instance.clearAll();
    messenger.showSnackBar(const SnackBar(content: Text('Your password was changed. Sign in with the new one.')));
    navigator.pop();
  }

  void _useDifferentEmail() {
    _resendTimer?.cancel();
    setState(() {
      _sentTo = null;
      _errors = const {};
      _code.clear();
    });
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: Form(
          key: _formKey,
          autovalidateMode: AutovalidateMode.onUserInteraction,
          child: ListView(
            padding: const EdgeInsets.symmetric(horizontal: 24),
            children: cascade([
              const SizedBox(height: 8),
              IconButton(
                onPressed: _sentTo == null ? () => Navigator.of(context).maybePop() : _useDifferentEmail,
                icon: const Icon(Icons.arrow_back, color: AppColors.textDark),
                padding: EdgeInsets.zero,
                alignment: Alignment.centerLeft,
              ),
              const SizedBox(height: 24),
              ...(_sentTo == null ? _emailStep() : _codeStep()),
              const SizedBox(height: 24),
            ]),
          ),
        ),
      ),
    );
  }

  List<Widget> _emailStep() => [
    Text('Reset your password.', style: AppTextStyles.heading(size: 28)),
    const SizedBox(height: 10),
    Text("Enter your email and we'll send you a 6-digit code.", style: AppTextStyles.body()),
    const SizedBox(height: 28),
    Text('EMAIL', style: AppTextStyles.label()),
    const SizedBox(height: 8),
    TextFormField(
      key: const ValueKey('email'),
      controller: _email,
      keyboardType: TextInputType.emailAddress,
      autocorrect: false,
      validator: Validators.email,
      forceErrorText: _errors['email'],
      onChanged: (_) => _clearError('email'),
      decoration: const InputDecoration(hintText: 'you@example.com'),
    ),
    const SizedBox(height: 28),
    PrimaryButton(label: 'Send code', icon: null, loading: _busy, onPressed: _sendCode),
  ];

  List<Widget> _codeStep() => [
    Text('Enter the code.', style: AppTextStyles.heading(size: 28)),
    const SizedBox(height: 10),
    Text(_sentMessage, style: AppTextStyles.body()),
    const SizedBox(height: 6),
    Text(_sentTo!, style: AppTextStyles.body(color: AppColors.textDark, weight: FontWeight.w700)),
    const SizedBox(height: 22),
    OtpInput(controller: _code, errorText: _errors['code'], shakeKey: _shake, enabled: !_busy, onCompleted: (_) => _clearError('code')),
    if (_errors['code'] != null) ...[
      const SizedBox(height: 8),
      Text(_errors['code']!, style: const TextStyle(color: AppColors.sos, fontSize: 12)),
    ],
    const SizedBox(height: 4),
    Align(
      alignment: Alignment.centerLeft,
      child: _resendIn > 0
          ? Padding(
              padding: const EdgeInsets.symmetric(vertical: 12),
              child: Text('Send a new code in 0:${_resendIn.toString().padLeft(2, '0')}', style: AppTextStyles.body(size: 13)),
            )
          : TextButton(
              onPressed: _busy ? null : _sendCode,
              style: TextButton.styleFrom(padding: EdgeInsets.zero),
              child: const Text('Send a new code', style: TextStyle(fontWeight: FontWeight.w600, color: AppColors.textDark)),
            ),
    ),
    const SizedBox(height: 14),
    Text('NEW PASSWORD', style: AppTextStyles.label()),
    const SizedBox(height: 8),
    TextFormField(
      key: const ValueKey('new-password'),
      controller: _password,
      obscureText: _obscure,
      validator: Validators.password,
      forceErrorText: _errors['new_password'],
      onChanged: (_) => _clearError('new_password'),
      decoration: InputDecoration(
        hintText: 'Create a new password',
        errorMaxLines: 3,
        suffixIcon: IconButton(
          tooltip: _obscure ? 'Show password' : 'Hide password',
          onPressed: () => setState(() => _obscure = !_obscure),
          icon: Icon(_obscure ? Icons.visibility_off_outlined : Icons.visibility_outlined, color: AppColors.textMuted),
        ),
      ),
    ),
    const SizedBox(height: 18),
    Text('CONFIRM PASSWORD', style: AppTextStyles.label()),
    const SizedBox(height: 8),
    TextFormField(
      key: const ValueKey('confirm-password'),
      controller: _confirm,
      obscureText: _obscure,
      validator: (v) => v == _password.text ? null : 'Passwords do not match',
      decoration: const InputDecoration(hintText: 'Re-enter your new password'),
    ),
    const SizedBox(height: 28),
    PrimaryButton(label: 'Change password', icon: null, loading: _busy, onPressed: _save),
  ];
}
