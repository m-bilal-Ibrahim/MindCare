import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_animate/flutter_animate.dart';

import '../../core/theme/app_colors.dart';
import '../motion/motion.dart';

/// Six boxes for a 6-digit email code. One hidden text field does the
/// typing, so paste and the phone's code autofill work; the boxes only show
/// it. [onCompleted] fires when the sixth digit is entered.
class OtpInput extends StatefulWidget {
  const OtpInput({
    super.key,
    required this.controller,
    required this.onCompleted,
    this.errorText,
    this.verified = false,
    this.enabled = true,
    this.autofocus = true,
    this.shakeKey = 0,
  });

  final TextEditingController controller;
  final ValueChanged<String> onCompleted;
  final String? errorText;
  final bool verified;
  final bool enabled;
  final bool autofocus;

  /// Bump to shake the boxes (after a wrong code).
  final int shakeKey;

  static const length = 6;

  @override
  State<OtpInput> createState() => _OtpInputState();
}

class _OtpInputState extends State<OtpInput> {
  final _focus = FocusNode();

  @override
  void initState() {
    super.initState();
    widget.controller.addListener(_changed);
    _focus.addListener(_changed);
  }

  @override
  void didUpdateWidget(OtpInput old) {
    super.didUpdateWidget(old);
    if (old.controller != widget.controller) {
      old.controller.removeListener(_changed);
      widget.controller.addListener(_changed);
    }
  }

  @override
  void dispose() {
    widget.controller.removeListener(_changed);
    _focus.dispose();
    super.dispose();
  }

  void _changed() => setState(() {});

  @override
  Widget build(BuildContext context) {
    final code = widget.controller.text;
    final error = widget.errorText != null;
    final active = _focus.hasFocus && !widget.verified ? code.length.clamp(0, OtpInput.length - 1) : -1;

    Widget boxes = Row(
      children: [
        for (var i = 0; i < OtpInput.length; i++) ...[
          if (i > 0) const SizedBox(width: 8),
          Expanded(child: _box(i < code.length ? code[i] : '', i == active, error)),
        ],
      ],
    );
    if (widget.shakeKey > 0 && !Motion.reduced(context)) {
      boxes = boxes.animate(key: ValueKey(widget.shakeKey)).shakeX(hz: 6, amount: 7, duration: 420.ms);
    }

    return Semantics(
      label: 'Email code, ${OtpInput.length} digits',
      textField: true,
      child: GestureDetector(
        behavior: HitTestBehavior.opaque,
        onTap: widget.enabled ? () => _focus.requestFocus() : null,
        child: Stack(
          children: [
            boxes,
            // The real input: invisible, on top, so taps, paste and autofill reach it.
            Positioned.fill(
              child: Opacity(
                opacity: 0,
                child: TextField(
                  key: const ValueKey('otp-field'),
                  controller: widget.controller,
                  focusNode: _focus,
                  enabled: widget.enabled && !widget.verified,
                  autofocus: widget.autofocus,
                  keyboardType: TextInputType.number,
                  autofillHints: const [AutofillHints.oneTimeCode],
                  inputFormatters: [FilteringTextInputFormatter.digitsOnly, LengthLimitingTextInputFormatter(OtpInput.length)],
                  showCursor: false,
                  enableInteractiveSelection: false,
                  decoration: const InputDecoration(border: InputBorder.none, filled: false, counterText: ''),
                  onChanged: (v) {
                    if (v.length == OtpInput.length) widget.onCompleted(v);
                  },
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _box(String digit, bool active, bool error) {
    final done = widget.verified;
    final border = done
        ? AppColors.progressActive
        : error
            ? AppColors.sos
            : active
                ? AppColors.primaryDark
                : AppColors.border;
    Widget text = Text(
      digit,
      style: TextStyle(fontSize: 22, fontWeight: FontWeight.w700, color: done ? AppColors.progressActive : AppColors.textDark),
    );
    if (digit.isNotEmpty && !Motion.reduced(context)) {
      text = text.animate(key: ValueKey('$digit-${widget.controller.text.length}')).scaleXY(begin: 0.4, end: 1, duration: 260.ms, curve: Curves.easeOutBack).fadeIn(duration: 140.ms);
    }
    return AnimatedContainer(
      duration: const Duration(milliseconds: 200),
      curve: Motion.easeOut,
      height: 56,
      alignment: Alignment.center,
      decoration: BoxDecoration(
        color: done ? AppColors.progressActive.withValues(alpha: 0.08) : Colors.white,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: border, width: active || error || done ? 1.8 : 1),
        boxShadow: [BoxShadow(color: border.withValues(alpha: active ? 0.18 : 0), blurRadius: 12, offset: const Offset(0, 4))],
      ),
      child: text,
    );
  }
}
