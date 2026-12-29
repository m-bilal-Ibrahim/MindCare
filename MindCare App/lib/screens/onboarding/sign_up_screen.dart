import 'dart:async';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'package:provider/provider.dart';

import '../../core/services/auth_api.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/validators.dart';
import '../../main.dart';
import '../../models/profile_data.dart';
import '../../providers/onboarding_provider.dart';
import '../../providers/profile_provider.dart';
import '../../providers/user_session_provider.dart';
import '../../widgets/auth/otp_input.dart';
import '../../widgets/common/primary_button.dart';
import '../../widgets/common/step_progress_bar.dart';
import '../../widgets/motion/motion.dart';
import '../../widgets/onboarding/signup_band.dart';
import '../../widgets/profile/character_avatar.dart';
import '../auth/forgot_password_screen.dart';
import '../auth/sign_in_screen.dart';
import 'feeling_checkin_screen.dart';

class SignUpScreen extends StatefulWidget {
  const SignUpScreen({super.key});

  @override
  State<SignUpScreen> createState() => _SignUpScreenState();
}

class _SignUpScreenState extends State<SignUpScreen> {
  final _formKey = GlobalKey<FormState>();
  final _nameController = TextEditingController();
  final _emailController = TextEditingController();
  final _passwordController = TextEditingController();
  final _confirmPasswordController = TextEditingController();

  String _gender = 'Woman';

  static const _genders = {
    'Woman': Gender.female,
    'Man': Gender.male,
    'Non-binary': Gender.other,
    'Prefer not to say': Gender.preferNotToSay,
  };

  // Bytes, not a File: dart:io files don't work in the browser.
  Uint8List? _photo;
  String _photoName = 'photo.jpg';
  bool _obscurePassword = true;
  bool _obscureConfirmPassword = true;
  bool _isAdultConfirmed = false;
  bool _submitting = false;

  /// Set once the account exists, so a retry after a failed sign-in
  /// doesn't try to register the same email again.
  bool _registered = false;

  // ----- Email code (proves the email is real before the account exists) -----
  final _codeController = TextEditingController();
  String? _codeSentTo;
  String? _verifiedFor;

  /// The server has the code switched off (404): sign up without one.
  bool _codeUnavailable = false;
  bool _codeBusy = false;
  String? _codeError;
  int _shake = 0;
  int _resendIn = 0;
  Timer? _resendTimer;

  String get _email => _emailController.text.trim();
  bool get _codeOpen => !_codeUnavailable && _codeSentTo == _email && _verifiedFor != _email;
  bool get _emailVerified => !_codeUnavailable && _verifiedFor == _email;

  /// Emails a code, then shows the six boxes under the email field.
  Future<void> _sendCode() async {
    final email = _email;
    setState(() {
      _codeBusy = true;
      _codeError = null;
    });
    try {
      final wait = await AuthApi.instance.sendSignupCode(email);
      if (!mounted) return;
      setState(() {
        _codeBusy = false;
        if (wait == null) {
          _codeUnavailable = true;
          return;
        }
        _codeSentTo = email;
        _codeController.clear();
        _startResendTimer(wait);
      });
    } on AuthException catch (e) {
      if (!mounted) return;
      setState(() {
        _codeBusy = false;
        _serverErrors = {'email': e.fieldErrors['email'] ?? e.message};
      });
    }
  }

  void _startResendTimer(int seconds) {
    _resendTimer?.cancel();
    _resendIn = seconds;
    _resendTimer = Timer.periodic(const Duration(seconds: 1), (t) {
      if (!mounted || _resendIn <= 1) {
        t.cancel();
        if (mounted) setState(() => _resendIn = 0);
        return;
      }
      setState(() => _resendIn--);
    });
  }

  /// Checks the typed code. Returns true when sign-up may go on.
  Future<bool> _checkCode() async {
    final email = _email;
    final code = _codeController.text;
    if (code.length != OtpInput.length) {
      setState(() {
        _codeError = 'Enter the 6-digit code from the email.';
        _shake++;
      });
      return false;
    }
    setState(() {
      _codeBusy = true;
      _codeError = null;
    });
    try {
      final verified = await AuthApi.instance.verifySignupCode(email, code);
      if (!mounted) return false;
      setState(() {
        _codeBusy = false;
        if (verified) {
          _verifiedFor = email;
        } else {
          _codeUnavailable = true;
        }
      });
      return true;
    } on AuthException catch (e) {
      if (!mounted) return false;
      setState(() {
        _codeBusy = false;
        _codeError = e.fieldErrors['code'] ?? e.message;
        _shake++;
        _codeController.clear();
      });
      return false;
    }
  }

  /// Six digits typed: check them, and carry on with sign-up if they're right.
  Future<void> _onCodeCompleted(String _) async {
    if (_codeBusy || _submitting) return;
    if (await _checkCode() && mounted) _onContinue();
  }

  void _useDifferentEmail() {
    _resendTimer?.cancel();
    setState(() {
      _codeSentTo = null;
      _codeError = null;
      _codeController.clear();
    });
  }

  Widget _accountLink(String label, Widget screen) => TextButton(
        onPressed: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => MobileFrame(child: screen))),
        style: TextButton.styleFrom(padding: const EdgeInsets.symmetric(horizontal: 2), minimumSize: const Size(0, 36)),
        child: Text(label, style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w700, color: AppColors.textDark, decoration: TextDecoration.underline)),
      );

  Widget _codeSection() {
    return Reveal(
      distance: 12,
      child: Container(
        margin: const EdgeInsets.only(top: 12),
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(color: AppColors.cardBackground, borderRadius: BorderRadius.circular(18)),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                const Icon(Icons.mark_email_unread_outlined, size: 18, color: AppColors.textDark),
                const SizedBox(width: 8),
                Text('Check your email', style: AppTextStyles.body(size: 14, color: AppColors.textDark, weight: FontWeight.w700)),
              ],
            ),
            const SizedBox(height: 6),
            Text.rich(
              TextSpan(
                style: AppTextStyles.body(size: 13),
                children: [
                  const TextSpan(text: 'If this email can be used, a code is on its way: '),
                  TextSpan(text: _codeSentTo, style: const TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark)),
                  const TextSpan(text: '. Check your spam folder too.'),
                ],
              ),
            ),
            const SizedBox(height: 8),
            Wrap(
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                Text('Already have a MindCare account? ', style: AppTextStyles.body(size: 13)),
                _accountLink('Sign in', const SignInScreen()),
                Text(' or ', style: AppTextStyles.body(size: 13)),
                _accountLink('reset your password', const ForgotPasswordScreen()),
              ],
            ),
            const SizedBox(height: 14),
            OtpInput(controller: _codeController, errorText: _codeError, shakeKey: _shake, enabled: !_codeBusy && !_submitting, onCompleted: _onCodeCompleted),
            if (_codeError != null) ...[
              const SizedBox(height: 8),
              Text(_codeError!, style: const TextStyle(color: AppColors.sos, fontSize: 12)),
            ],
            const SizedBox(height: 6),
            // Wraps onto two lines on narrow phones instead of overflowing.
            Wrap(
              alignment: WrapAlignment.spaceBetween,
              crossAxisAlignment: WrapCrossAlignment.center,
              spacing: 12,
              children: [
                if (_resendIn > 0)
                  Padding(
                    padding: const EdgeInsets.symmetric(vertical: 12),
                    child: Text('Resend code in 0:${_resendIn.toString().padLeft(2, '0')}', style: AppTextStyles.body(size: 13)),
                  )
                else
                  TextButton(
                    onPressed: _codeBusy ? null : _sendCode,
                    style: TextButton.styleFrom(padding: EdgeInsets.zero),
                    child: const Text('Resend code', style: TextStyle(fontWeight: FontWeight.w600, color: AppColors.textDark)),
                  ),
                TextButton(
                  onPressed: _useDifferentEmail,
                  style: TextButton.styleFrom(padding: EdgeInsets.zero),
                  child: const Text('Use a different email', style: TextStyle(color: AppColors.textMuted)),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  /// Field errors from the backend (keys are its field names), shown under
  /// the matching input until that input is edited.
  Map<String, String> _serverErrors = const {};

  @override
  void dispose() {
    _nameController.dispose();
    _emailController.dispose();
    _codeController.dispose();
    _resendTimer?.cancel();
    _passwordController.dispose();
    _confirmPasswordController.dispose();
    super.dispose();
  }

  Future<void> _pickPhoto() async {
    try {
      final picker = ImagePicker();
      final picked = await picker.pickImage(source: ImageSource.gallery, imageQuality: 80);
      if (picked != null) {
        final bytes = await picked.readAsBytes();
        if (!mounted) return;
        // Same limit as the backend.
        if (bytes.length > 5 * 1024 * 1024) {
          ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Photo must be 5 MB or smaller.')));
          return;
        }
        setState(() {
          _photo = bytes;
          _photoName = picked.name.isEmpty ? 'photo.jpg' : picked.name;
        });
        context.read<OnboardingProvider>().setPhoto(picked.path);
      }
    } catch (_) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text("Couldn't access photos. Check app permissions in Settings.")));
      }
    }
  }

  String? _validateConfirmPassword(String? value) {
    if (value == null || value.isEmpty) return 'Please confirm your password';
    if (value != _passwordController.text) return 'Passwords do not match';
    return null;
  }

  void _clearServerError(String field) {
    if (!_serverErrors.containsKey(field)) return;
    setState(() => _serverErrors = Map.of(_serverErrors)..remove(field));
  }

  /// Creates the account, signs in, then moves on to the check-in step.
  /// Date of birth is not asked here; the backend asks for it later.
  Future<void> _onContinue() async {
    if (_submitting) return;
    setState(() => _serverErrors = const {});
    if (!_formKey.currentState!.validate()) return;

    final name = _nameController.text.trim();
    final email = _emailController.text.trim();
    final password = _passwordController.text;

    // Prove the email first, when the backend offers codes.
    if (!_registered && !_codeUnavailable && _verifiedFor != email) {
      if (_codeSentTo != email) {
        await _sendCode();
        if (!_codeUnavailable) return; // wait for the code (or the error under email)
      } else if (!await _checkCode()) {
        return;
      }
      if (!mounted) return;
    }

    setState(() => _submitting = true);
    try {
      if (!_registered) {
        await AuthApi.instance.registerPatient(
          email: email,
          password: password,
          fullName: name,
          isAdultConfirmed: _isAdultConfirmed,
          emailCode: _verifiedFor == email ? _codeController.text : null,
        );
        _registered = true;
      }
      await AuthApi.instance.login(email: email, password: password);
    } on AuthException catch (e) {
      if (!mounted) return;
      final codeRejected = e.fieldErrors['email_code'];
      setState(() {
        _submitting = false;
        _serverErrors = e.fieldErrors;
        if (codeRejected != null) {
          // The code expired or was used: get a fresh one.
          _verifiedFor = null;
          _codeSentTo = null;
          _codeController.clear();
          _serverErrors = {...e.fieldErrors, 'email': codeRejected};
        }
      });
      // Errors without a visible field (e.g. profile.timezone) go in a toast.
      const shown = {'full_name', 'email', 'email_code', 'password', 'is_adult_confirmed'};
      final hidden = e.fieldErrors.entries.where((f) => !shown.contains(f.key));
      final text = hidden.isNotEmpty ? hidden.first.value : (e.fieldErrors.isEmpty ? e.message : null);
      if (text != null) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(text)));
      }
      return;
    }
    if (!mounted) return;

    final provider = context.read<OnboardingProvider>();
    provider.setFullName(name);
    provider.setGender(_gender);
    provider.setEmail(email);
    context.read<UserSessionProvider>().setName(name);
    unawaited(_saveToProfile(context.read<ProfileProvider>(), ScaffoldMessenger.of(context)));

    // The password has done its job; don't keep it around in the form.
    _passwordController.clear();
    _confirmPasswordController.clear();
    setState(() => _submitting = false);

    Navigator.of(context).push(StepRoute(builder: (_) => const MobileFrame(child: FeelingCheckinScreen())));
  }

  /// Registration takes neither gender nor photo, so save them to the profile
  /// once signed in. Runs behind step 2; both can be redone in the Me tab.
  Future<void> _saveToProfile(ProfileProvider profile, ScaffoldMessengerState messenger) async {
    final photo = _photo;
    final photoName = _photoName;
    await profile.update({'gender': _genders[_gender]!.api});
    if (photo == null) return;
    final error = await profile.uploadPhoto(photo, photoName);
    if (error != null) {
      messenger.showSnackBar(const SnackBar(content: Text("Your photo couldn't be saved. You can add it again in Me → Personal details.")));
    }
  }

  /// Continue stays pinned at the bottom (like the web sign-up), over a
  /// soft fade so the form scrolls underneath it.
  Widget _sticky(Widget button) => Container(
    padding: const EdgeInsets.fromLTRB(24, 14, 24, 16),
    decoration: BoxDecoration(
      gradient: LinearGradient(
        begin: Alignment.topCenter,
        end: Alignment.bottomCenter,
        colors: [AppColors.background.withValues(alpha: 0), AppColors.background, AppColors.background],
        stops: const [0, 0.35, 1],
      ),
    ),
    child: button,
  );

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: Form(
          key: _formKey,
          autovalidateMode: AutovalidateMode.onUserInteraction,
          child: Column(
            children: [
              Expanded(
                child: ListView(
                  padding: const EdgeInsets.symmetric(horizontal: 24),
                  children: cascade([
                    const SizedBox(height: 8),
                    IconButton(
                      onPressed: () => Navigator.of(context).maybePop(),
                      icon: const Icon(Icons.arrow_back, color: AppColors.textDark),
                      padding: EdgeInsets.zero,
                      alignment: Alignment.centerLeft,
                    ),
                    const SizedBox(height: 4),
                    const SignupBand(step: 1, total: 3, lead: "Let's get to ", accent: 'know you.'),
                    const SizedBox(height: 14),
                    const StepProgressBar(currentStep: 1, totalSteps: 3),
                    const SizedBox(height: 18),
                    Text('A few basics. You choose what your therapist sees later.', style: AppTextStyles.body()),
                    const SizedBox(height: 24),
                    Row(
                      children: [
                        GestureDetector(
                          onTap: _pickPhoto,
                          child: Stack(
                            children: [
                              BreathingGlow(
                                color: const Color(0xFFDA9A8A),
                                child: _photo != null
                                    ? CircleAvatar(radius: 38, backgroundImage: MemoryImage(_photo!))
                                    : CharacterAvatar(gender: _genders[_gender], size: 76),
                              ),
                              Positioned(
                                bottom: 0,
                                right: 0,
                                child: Container(
                                  padding: const EdgeInsets.all(6),
                                  decoration: const BoxDecoration(color: AppColors.textDark, shape: BoxShape.circle),
                                  child: const Icon(Icons.camera_alt, color: Colors.white, size: 14),
                                ),
                              ),
                            ],
                          ),
                        ),
                        const SizedBox(width: 16),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              const Text(
                                'Add a photo',
                                style: TextStyle(fontWeight: FontWeight.w600, color: AppColors.textDark),
                              ),
                              const SizedBox(height: 2),
                              Text('Optional. Without one, this character stands in for you.', style: AppTextStyles.body(size: 13)),
                            ],
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 22),
                    Text('FULL NAME', style: AppTextStyles.label()),
                    const SizedBox(height: 8),
                    TextFormField(
                      controller: _nameController,
                      textCapitalization: TextCapitalization.words,
                      validator: Validators.fullName,
                      forceErrorText: _serverErrors['full_name'],
                      onChanged: (_) {
                        _clearServerError('full_name');
                        setState(() {});
                      },
                      decoration: const InputDecoration(hintText: 'Your full name'),
                    ),
                    const SizedBox(height: 18),
                    Text('GENDER', style: AppTextStyles.label()),
                    const SizedBox(height: 8),
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 14),
                      decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(16)),
                      child: DropdownButtonHideUnderline(
                        child: DropdownButton<String>(
                          value: _gender,
                          isExpanded: true,
                          items: const ['Woman', 'Man', 'Non-binary', 'Prefer not to say'].map((g) => DropdownMenuItem(value: g, child: Text(g))).toList(),
                          onChanged: (value) => setState(() => _gender = value ?? _gender),
                        ),
                      ),
                    ),
                    const SizedBox(height: 18),
                    Text('EMAIL', style: AppTextStyles.label()),
                    const SizedBox(height: 8),
                    TextFormField(
                      controller: _emailController,
                      keyboardType: TextInputType.emailAddress,
                      autocorrect: false,
                      validator: Validators.email,
                      forceErrorText: _serverErrors['email'],
                      onChanged: (_) {
                        _clearServerError('email');
                        // A different email means a different account to create
                        // (and a new code, which _codeOpen works out).
                        setState(() => _registered = false);
                      },
                      decoration: InputDecoration(
                        hintText: 'you@example.com',
                        suffixIcon: _emailVerified ? const Icon(Icons.verified_rounded, color: AppColors.progressActive) : null,
                      ),
                    ),
                    AnimatedSize(
                      duration: const Duration(milliseconds: 380),
                      curve: Motion.easeOut,
                      alignment: Alignment.topCenter,
                      child: _codeOpen
                          ? _codeSection()
                          : _emailVerified
                              ? Padding(
                                  padding: const EdgeInsets.only(top: 8, left: 4),
                                  child: Text('Email verified', style: AppTextStyles.body(size: 12, color: AppColors.progressActive, weight: FontWeight.w600)),
                                )
                              : const SizedBox(width: double.infinity),
                    ),
                    const SizedBox(height: 22),
                    Text('PASSWORD', style: AppTextStyles.label()),
                    const SizedBox(height: 8),
                    TextFormField(
                      controller: _passwordController,
                      obscureText: _obscurePassword,
                      validator: Validators.password,
                      forceErrorText: _serverErrors['password'],
                      onChanged: (_) => _clearServerError('password'),
                      decoration: InputDecoration(
                        hintText: 'Create a password',
                        suffixIcon: IconButton(
                          onPressed: () => setState(() => _obscurePassword = !_obscurePassword),
                          icon: Icon(_obscurePassword ? Icons.visibility_off_outlined : Icons.visibility_outlined, color: AppColors.textMuted),
                        ),
                      ),
                    ),
                    const SizedBox(height: 6),
                    Text('At least 8 characters, with upper, lower, a number, and a symbol.', style: AppTextStyles.body(size: 12)),
                    const SizedBox(height: 18),
                    Text('CONFIRM PASSWORD', style: AppTextStyles.label()),
                    const SizedBox(height: 8),
                    TextFormField(
                      controller: _confirmPasswordController,
                      obscureText: _obscureConfirmPassword,
                      validator: _validateConfirmPassword,
                      decoration: InputDecoration(
                        hintText: 'Re-enter your password',
                        suffixIcon: IconButton(
                          onPressed: () => setState(() => _obscureConfirmPassword = !_obscureConfirmPassword),
                          icon: Icon(_obscureConfirmPassword ? Icons.visibility_off_outlined : Icons.visibility_outlined, color: AppColors.textMuted),
                        ),
                      ),
                    ),
                    const SizedBox(height: 18),
                    FormField<bool>(
                      initialValue: _isAdultConfirmed,
                      forceErrorText: _serverErrors['is_adult_confirmed'],
                      validator: (_) => _isAdultConfirmed ? null : 'Please confirm you are 18 or older',
                      builder: (field) => Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          InkWell(
                            borderRadius: BorderRadius.circular(12),
                            onTap: () {
                              setState(() => _isAdultConfirmed = !_isAdultConfirmed);
                              field.didChange(_isAdultConfirmed);
                              _clearServerError('is_adult_confirmed');
                            },
                            child: Row(
                              children: [
                                Checkbox(
                                  value: _isAdultConfirmed,
                                  activeColor: AppColors.primaryDark,
                                  onChanged: (value) {
                                    setState(() => _isAdultConfirmed = value ?? false);
                                    field.didChange(_isAdultConfirmed);
                                    _clearServerError('is_adult_confirmed');
                                  },
                                ),
                                Expanded(
                                  child: Text('I confirm I am 18 or older', style: AppTextStyles.body(size: 15, color: AppColors.textDark)),
                                ),
                              ],
                            ),
                          ),
                          if (field.hasError)
                            Padding(
                              padding: const EdgeInsets.only(left: 12, top: 2),
                              child: Text(field.errorText!, style: TextStyle(color: Theme.of(context).colorScheme.error, fontSize: 12)),
                            ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 12),
                  ]),
                ),
              ),
              _sticky(PrimaryButton(label: 'Continue', loading: _submitting || _codeBusy, onPressed: _onContinue)),
            ],
          ),
        ),
      ),
    );
  }
}
