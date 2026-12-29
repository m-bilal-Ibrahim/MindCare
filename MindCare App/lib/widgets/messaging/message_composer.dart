import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../core/theme/app_colors.dart';

/// The box a message is typed in, with its send button. Enter sends;
/// Shift+Enter starts a new line.
class MessageComposer extends StatelessWidget {
  const MessageComposer({super.key, required this.controller, required this.sending, required this.onSend, this.maxLength = 2000, this.hint = 'Write a message'});
  final TextEditingController controller;
  final bool sending;
  final VoidCallback onSend;
  final int maxLength;
  final String hint;

  KeyEventResult _onKey(FocusNode _, KeyEvent event) {
    final enter = event.logicalKey == LogicalKeyboardKey.enter || event.logicalKey == LogicalKeyboardKey.numpadEnter;
    if (!enter || event is KeyUpEvent) return KeyEventResult.ignored;
    if (!HardwareKeyboard.instance.isShiftPressed) {
      if (event is KeyDownEvent) onSend();
      return KeyEventResult.handled;
    }
    final v = controller.value;
    final at = v.selection.isValid ? v.selection : TextSelection.collapsed(offset: v.text.length);
    controller.value = TextEditingValue(
      text: v.text.replaceRange(at.start, at.end, '\n'),
      selection: TextSelection.collapsed(offset: at.start + 1),
    );
    return KeyEventResult.handled;
  }

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.fromLTRB(16, 4, 16, 12),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.end,
          children: [
            Expanded(
              child: Focus(
                canRequestFocus: false,
                skipTraversal: true,
                onKeyEvent: _onKey,
                child: TextField(
                  controller: controller,
                  // Phones: "text" shows the keyboard's own Send key. Browsers
                  // need "multiline", or they drop the new line.
                  keyboardType: kIsWeb ? TextInputType.multiline : TextInputType.text,
                  textInputAction: TextInputAction.send,
                  onEditingComplete: () {}, // keeps the keyboard open
                  onSubmitted: (_) {
                    if (!HardwareKeyboard.instance.isShiftPressed) onSend();
                  },
                  minLines: 1,
                  maxLines: 4,
                  maxLength: maxLength,
                  textCapitalization: TextCapitalization.sentences,
                  // Only counts out loud once the limit is near.
                  buildCounter: (_, {required currentLength, required isFocused, maxLength}) =>
                      currentLength < this.maxLength * 0.75 ? null : Text('$currentLength / $maxLength'),
                  decoration: InputDecoration(
                    hintText: hint,
                    filled: true,
                    fillColor: Colors.white,
                    contentPadding: const EdgeInsets.symmetric(horizontal: 18, vertical: 13),
                    border: OutlineInputBorder(borderRadius: BorderRadius.circular(24), borderSide: BorderSide.none),
                  ),
                ),
              ),
            ),
            const SizedBox(width: 8),
            ValueListenableBuilder(
              valueListenable: controller,
              builder: (_, value, __) => IconButton.filled(
                tooltip: 'Send',
                style: IconButton.styleFrom(backgroundColor: AppColors.primaryDark, foregroundColor: Colors.white, fixedSize: const Size(48, 48)),
                onPressed: sending || value.text.trim().isEmpty ? null : onSend,
                icon: const Icon(Icons.send_rounded, size: 20),
              ),
            ),
          ],
        ),
      );
}
