import 'package:flutter/material.dart';
import '../../widgets/motion/motion.dart';
import '../../core/services/auth_api.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/app_feedback.dart';
import '../../core/utils/validators.dart';
import '../../widgets/common/primary_button.dart';

/// Forgot password: email, then the 6-digit code and a new password.
class ForgotPasswordScreen extends StatefulWidget {
  const ForgotPasswordScreen({super.key});

  @override
  State<ForgotPasswordScreen> createState() => _ForgotPasswordScreenState();
}

class _ForgotPasswordScreenState extends State<ForgotPasswordScreen> {
  final _formKey = GlobalKey<FormState>();
  final _email = TextEditingController();
  final _code = TextEditingController();
  final _password = TextEditingController();
  final _confirm = TextEditingController();
  Map<String, String> _errors = const {};
  bool _busy = false;

  /// The backend's "we've sent a code" text once step one is done.
  String? _notice;

  @override
  void dispose() {
    for (final c in [_email, _code, _password, _confirm]) {
      c.dispose();
    }
    super.dispose();
  }

  Future<void> _run(Future<void> Function() call) async {
    setState(() {
      _busy = true;
      _errors = const {};
    });
    try {
      await call();
    } on AuthException catch (e) {
      if (!mounted) return;
      setState(() => _errors = e.fieldErrors);
      if (e.fieldErrors.isEmpty) showMessage(context, e.message);
    }
    if (mounted) setState(() => _busy = false);
  }

  Future<void> _send() => _run(() async {
        final notice = await AuthApi.instance.requestPasswordReset(_email.text.trim());
        if (mounted) setState(() => _notice = notice);
      });

  Future<void> _reset() => _run(() async {
        await AuthApi.instance.confirmPasswordReset(email: _email.text.trim(), code: _code.text.trim(), newPassword: _password.text);
        if (!mounted) return;
        showMessage(context, 'Your password was changed. Sign in again.');
        Navigator.of(context).pop();
      });

  Widget _field(TextEditingController c, String label, String key, String hint, {bool secret = false, TextInputType? keyboard, String? Function(String?)? validator}) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(label, style: AppTextStyles.label()),
          const SizedBox(height: 8),
          TextFormField(
            controller: c,
            obscureText: secret,
            keyboardType: keyboard,
            autocorrect: false,
            validator: validator,
            decoration: InputDecoration(hintText: hint, errorText: _errors[key], errorMaxLines: 3),
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final codeStep = _notice != null;
    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.fromLTRB(24, 12, 24, 24),
          child: Form(
            key: _formKey,
            autovalidateMode: AutovalidateMode.onUserInteraction,
            child: ListView(
              children: cascade([
                IconButton(
                  onPressed: () => Navigator.of(context).maybePop(),
                  icon: const Icon(Icons.arrow_back, color: AppColors.textDark),
                  alignment: Alignment.centerLeft,
                ),
                const SizedBox(height: 16),
                Text(codeStep ? 'Enter the code.' : 'Reset your password.', style: AppTextStyles.heading(size: 28)),
                const SizedBox(height: 8),
                Text(_notice ?? "Enter your email and we'll send you a 6-digit code.", style: AppTextStyles.body()),
                const SizedBox(height: 24),
                if (!codeStep) _field(_email, 'EMAIL', 'email', 'you@example.com', keyboard: TextInputType.emailAddress, validator: Validators.email),
                if (codeStep) ...[
                  _field(_code, 'CODE', 'code', '6-digit code', keyboard: TextInputType.number, validator: (v) => RegExp(r'^\d{6}$').hasMatch((v ?? '').trim()) ? null : 'Enter the 6-digit code from the email.'),
                  _field(_password, 'NEW PASSWORD', 'new_password', 'At least 8 characters', secret: true, validator: Validators.password),
                  _field(_confirm, 'CONFIRM PASSWORD', 'confirm', 'Repeat it', secret: true, validator: (v) => v == _password.text ? null : "Passwords don't match"),
                ],
                const SizedBox(height: 8),
                PrimaryButton(
                  label: codeStep ? 'Change password' : 'Send code',
                  icon: null,
                  loading: _busy,
                  onPressed: () {
                    if (_formKey.currentState!.validate()) codeStep ? _reset() : _send();
                  },
                ),
                if (codeStep) TextButton(onPressed: _busy ? null : _send, child: const Text('Send a new code', style: TextStyle(color: AppColors.textDark))),
              ]),
            ),
          ),
        ),
      ),
    );
  }
}
