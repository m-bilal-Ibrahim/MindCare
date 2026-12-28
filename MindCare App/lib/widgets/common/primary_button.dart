import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../motion/motion.dart';

/// The app's main button. It glows on hover, gives under the finger, and its
/// icon slides forward.
class PrimaryButton extends StatefulWidget {
  const PrimaryButton({
    super.key,
    required this.label,
    required this.onPressed,
    this.icon = Icons.arrow_forward,
    this.loading = false,
    this.backgroundColor,
  });

  final String label;
  final VoidCallback? onPressed;
  final IconData? icon;
  final bool loading;
  final Color? backgroundColor;

  @override
  State<PrimaryButton> createState() => _PrimaryButtonState();
}

class _PrimaryButtonState extends State<PrimaryButton> {
  bool _hover = false;
  bool _down = false;

  @override
  Widget build(BuildContext context) {
    final enabled = widget.onPressed != null && !widget.loading;
    final move = enabled && !Motion.reduced(context);
    final color = widget.backgroundColor ?? AppColors.primaryDark;
    const quick = Duration(milliseconds: 200);

    return MouseRegion(
      onEnter: (_) => setState(() => _hover = true),
      onExit: (_) => setState(() => _hover = false),
      child: Listener(
        onPointerDown: (_) => setState(() => _down = true),
        onPointerUp: (_) => setState(() => _down = false),
        onPointerCancel: (_) => setState(() => _down = false),
        child: AnimatedScale(
          scale: move && _down ? 0.97 : 1,
          duration: quick,
          curve: Motion.easeOut,
          child: AnimatedContainer(
            duration: quick,
            width: double.infinity,
            height: 58,
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(18),
              boxShadow: [BoxShadow(color: color.withValues(alpha: enabled && _hover ? 0.35 : 0), blurRadius: 20, offset: const Offset(0, 8))],
            ),
            child: ElevatedButton(
              onPressed: enabled ? widget.onPressed : null,
              style: ElevatedButton.styleFrom(
                backgroundColor: color,
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(18)),
                elevation: 0,
              ),
              child: widget.loading
                  ? const SizedBox(
                      width: 22,
                      height: 22,
                      child: CircularProgressIndicator(color: Colors.white, strokeWidth: 2.4),
                    )
                  : Row(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        Flexible(
                          child: FittedBox(
                            fit: BoxFit.scaleDown,
                            child: Text(widget.label, style: AppTextStyles.button()),
                          ),
                        ),
                        if (widget.icon != null) ...[
                          const SizedBox(width: 8),
                          AnimatedSlide(
                            offset: Offset(move && (_hover || _down) ? 0.3 : 0, 0),
                            duration: quick,
                            curve: Motion.easeOut,
                            child: Icon(widget.icon, color: Colors.white, size: 18),
                          ),
                        ],
                      ],
                    ),
            ),
          ),
        ),
      ),
    );
  }
}
