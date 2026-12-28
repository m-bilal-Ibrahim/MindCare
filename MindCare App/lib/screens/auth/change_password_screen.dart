import 'package:flutter/material.dart';

import '../../widgets/motion/motion.dart';
import '../../core/services/api_client.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/app_feedback.dart';
import '../../widgets/common/primary_button.dart';

/// Shown after sign-in when the backend says `must_change_password`.
class ChangePasswordScreen extends StatefulWidget {
  const ChangePasswordScreen({super.key});

  @override
  State<ChangePasswordScreen> createState() => _ChangePasswordScreenState();
}

class _ChangePasswordScreenState extends State<ChangePasswordScreen> {
  final _current = TextEditingController();
  final _next = TextEditingController();
  Map<String, String> _errors = const {};
  bool _saving = false;

  @override
  void dispose() {
    _current.dispose();
    _next.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    setState(() {
      _saving = true;
      _errors = const {};
    });
    try {
      final body = await ApiClient.instance.post('/accounts/password/change/', {'current_password': _current.text, 'new_password': _next.text}) as Map<String, dynamic>;
      // Every other session is signed out; this device gets a new pair.
      await const SecureTokenStore().save(access: body['access'] as String, refresh: body['refresh'] as String?);
      if (!mounted) return;
      showMessage(context, 'Your password was changed.');
      Navigator.of(context).pop();
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() => _errors = e.fieldErrors);
      if (e.fieldErrors.isEmpty) showMessage(context, e.message);
    }
    if (mounted) setState(() => _saving = false);
  }

  @override
  Widget build(BuildContext context) {
    return PopScope(
      canPop: false,
      child: Scaffold(
        backgroundColor: AppColors.background,
        body: SafeArea(
          child: ListView(
            padding: const EdgeInsets.all(24),
            children: cascade([
              Text('Choose a new password.', style: AppTextStyles.heading(size: 28)),
              const SizedBox(height: 8),
              Text('Your account needs a new password before you continue.', style: AppTextStyles.body()),
              const SizedBox(height: 24),
              TextField(controller: _current, obscureText: true, decoration: InputDecoration(hintText: 'Current password', errorText: _errors['current_password'], errorMaxLines: 3)),
              const SizedBox(height: 14),
              TextField(controller: _next, obscureText: true, decoration: InputDecoration(hintText: 'New password', errorText: _errors['new_password'], errorMaxLines: 3)),
              const SizedBox(height: 24),
              PrimaryButton(label: 'Change password', icon: null, loading: _saving, onPressed: _save),
            ]),
          ),
        ),
      ),
    );
  }
}
