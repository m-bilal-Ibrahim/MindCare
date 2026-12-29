import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../models/payment_data.dart';
import '../common/skeleton.dart';
import '../motion/motion.dart';

/// Card colours of the payment methods, in order.
const paymentCardColors = [AppColors.amber, AppColors.accent, Color(0xFFFFDF9E)];

/// The payment screens' frame: dark brown with a glow on top, and a light
/// sheet with a grab handle that fills the rest of the screen.
class PaymentScaffold extends StatelessWidget {
  const PaymentScaffold({super.key, required this.title, required this.header, required this.sheet, this.onRefresh});
  final String title;
  final List<Widget> header;
  final List<Widget> sheet;
  final Future<void> Function()? onRefresh;

  @override
  Widget build(BuildContext context) {
    Widget page = CustomScrollView(
      physics: const AlwaysScrollableScrollPhysics(),
      slivers: [
        SliverSafeArea(
          bottom: false,
          sliver: SliverPadding(
            padding: const EdgeInsets.fromLTRB(12, 8, 24, 0),
            sliver: SliverToBoxAdapter(
              child: Row(
                children: [
                  IconButton(
                    tooltip: 'Back',
                    onPressed: () => Navigator.of(context).maybePop(),
                    icon: const Icon(Icons.chevron_left, color: Colors.white),
                  ),
                  const SizedBox(width: 4),
                  Expanded(child: Text(title, style: AppTextStyles.heading(size: 24).copyWith(color: Colors.white))),
                ],
              ),
            ),
          ),
        ),
        SliverPadding(
          padding: const EdgeInsets.fromLTRB(24, 16, 24, 26),
          sliver: SliverToBoxAdapter(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: cascade(header)),
          ),
        ),
        SliverFillRemaining(
          hasScrollBody: false,
          child: Reveal(
            index: 2,
            child: Container(
              padding: EdgeInsets.fromLTRB(20, 10, 20, 28 + MediaQuery.paddingOf(context).bottom),
              decoration: const BoxDecoration(
                color: AppColors.background,
                borderRadius: BorderRadius.vertical(top: Radius.circular(32)),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Center(
                    child: Container(
                      width: 40,
                      height: 4,
                      decoration: BoxDecoration(color: AppColors.progressTrack, borderRadius: BorderRadius.circular(2)),
                    ),
                  ),
                  const SizedBox(height: 14),
                  ...sheet,
                ],
              ),
            ),
          ),
        ),
      ],
    );
    if (onRefresh != null) page = RefreshIndicator(color: AppColors.progressActive, onRefresh: onRefresh!, child: page);

    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: SystemUiOverlayStyle.light,
      child: Scaffold(
        backgroundColor: AppColors.primaryDark,
        body: DecoratedBox(
          decoration: const BoxDecoration(
            gradient: RadialGradient(
              center: Alignment(1.1, -0.75),
              radius: 1.1,
              colors: [Color(0xFFCD5813), AppColors.primaryDark, Color(0xFF3F1203)],
              stops: [0, 0.55, 1],
            ),
          ),
          child: SizedBox.expand(child: page),
        ),
      ),
    );
  }
}

/// A large amount with a smaller, fainter currency.
class BigAmount extends StatelessWidget {
  const BigAmount(this.amountPkr, {super.key, this.color = Colors.white, this.size = 44});
  final int amountPkr;
  final Color color;
  final double size;

  @override
  Widget build(BuildContext context) {
    TextStyle style(double s, double alpha) =>
        AppTextStyles.body(size: s, color: color.withValues(alpha: alpha), weight: FontWeight.w800).copyWith(height: 1.1, letterSpacing: -0.5);
    return Semantics(
      label: pkr(amountPkr),
      excludeSemantics: true,
      child: FittedBox(
        fit: BoxFit.scaleDown,
        child: Row(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.baseline,
          textBaseline: TextBaseline.alphabetic,
          children: [
            Text('PKR ', style: style(size * 0.5, 0.65)),
            CountUp(value: amountPkr, format: (v) => pkr(v).substring(4), style: style(size, 1)),
          ],
        ),
      ),
    );
  }
}

/// Rounded button on the dark top: white when [filled], else see-through.
class PaymentPill extends StatelessWidget {
  const PaymentPill({super.key, required this.label, required this.icon, required this.onTap, this.filled = false});
  final String label;
  final IconData icon;
  final VoidCallback onTap;
  final bool filled;

  @override
  Widget build(BuildContext context) {
    final color = filled ? AppColors.textDark : Colors.white;
    return Semantics(
      button: true,
      child: PressScale(
        onTap: onTap,
        radius: 24,
        tint: AppColors.accent,
        child: Container(
          height: 48,
          padding: const EdgeInsets.symmetric(horizontal: 15),
          decoration: BoxDecoration(color: filled ? Colors.white : Colors.white.withValues(alpha: 0.14), borderRadius: BorderRadius.circular(24)),
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(icon, size: 18, color: color),
              const SizedBox(width: 8),
              Flexible(
                child: FittedBox(
                  fit: BoxFit.scaleDown,
                  child: Text(label, style: TextStyle(color: color, fontWeight: FontWeight.w700)),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// The edges of the payment cards, peeking in from the right.
class CardFan extends StatelessWidget {
  const CardFan({super.key, required this.onTap});
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      button: true,
      label: 'Ways to pay',
      child: PressScale(
        wash: false,
        radius: 20,
        tint: AppColors.accent,
        onTap: onTap,
        child: SizedBox(
          width: 76,
          height: 132,
          child: Stack(
            children: [
              for (final (i, c) in paymentCardColors.indexed)
                Positioned(
                  left: i * 21,
                  top: 0,
                  bottom: 0,
                  width: 76,
                  child: FloatBob(
                    distance: 3,
                    delay: Duration(milliseconds: 250 * i),
                    child: Container(
                      decoration: BoxDecoration(
                        gradient: LinearGradient(begin: Alignment.topLeft, end: Alignment.bottomRight, colors: [Color.lerp(c, Colors.white, 0.2)!, c]),
                        borderRadius: BorderRadius.circular(20),
                      ),
                    ),
                  ),
                ),
            ],
          ),
        ),
      ),
    );
  }
}

/// One way to pay, as a bank card: name, account, and round buttons that sit
/// over its lower edge (copy, and QR code when there is one).
class PayMethodCard extends StatelessWidget {
  const PayMethodCard({super.key, required this.method, required this.color});
  final PayMethod method;
  final Color color;

  void _copy(BuildContext context) {
    Clipboard.setData(ClipboardData(text: method.accountNumber));
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(SnackBar(content: Text('${method.kindLabel} number copied.')));
  }

  void _showQr(BuildContext context) {
    showDialog<void>(
      context: context,
      builder: (d) => Dialog(
        backgroundColor: Colors.white,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(24)),
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(method.kindLabel, style: AppTextStyles.heading(size: 22)),
              const SizedBox(height: 16),
              ClipRRect(
                borderRadius: BorderRadius.circular(12),
                child: SizedBox.square(
                  dimension: 220,
                  child: Image.network(
                    method.qrUrl!,
                    fit: BoxFit.contain,
                    semanticLabel: '${method.kindLabel} QR code',
                    loadingBuilder: skeletonWhileLoading,
                    // The link only works for 5 minutes.
                    errorBuilder: (_, __, ___) => Center(
                      child: Text('Close this and pull down to refresh the QR code.', textAlign: TextAlign.center, style: AppTextStyles.body(size: 13)),
                    ),
                  ),
                ),
              ),
              const SizedBox(height: 12),
              TextButton(onPressed: () => Navigator.pop(d), child: const Text('Close', style: TextStyle(color: AppColors.textDark, fontWeight: FontWeight.w700))),
            ],
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    const ink = AppColors.textDark;
    return Stack(
      children: [
        Container(
          margin: const EdgeInsets.only(bottom: 22),
          constraints: const BoxConstraints(minHeight: 164),
          clipBehavior: Clip.antiAlias,
          decoration: BoxDecoration(
            color: color,
            borderRadius: BorderRadius.circular(24),
            boxShadow: [BoxShadow(color: color.withValues(alpha: 0.4), blurRadius: 22, offset: const Offset(0, 12))],
          ),
          child: CustomPaint(
            painter: const _CardCircles(),
            child: Padding(
              padding: const EdgeInsets.fromLTRB(18, 16, 18, 38),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Icon(
                        switch (method.kind) {
                          'bank_transfer' => Icons.account_balance_outlined,
                          'raast' => Icons.bolt_outlined,
                          'nayapay' => Icons.credit_card_outlined,
                          _ => Icons.smartphone_outlined, // JazzCash, Easypaisa
                        },
                        size: 20,
                        color: ink,
                      ),
                      const SizedBox(width: 8),
                      Expanded(child: Text(method.kindLabel, style: const TextStyle(color: ink, fontWeight: FontWeight.w700, fontSize: 16))),
                      if (method.isDemo)
                        Flexible(
                          child: Container(
                          padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 4),
                          decoration: BoxDecoration(color: Colors.white.withValues(alpha: 0.75), borderRadius: BorderRadius.circular(12)),
                          child: const Text('Demo, no real money', style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700, color: ink)),
                          ),
                        ),
                    ],
                  ),
                  const SizedBox(height: 20),
                  SelectableText(method.accountNumber, style: const TextStyle(color: ink, fontSize: 19, fontWeight: FontWeight.w800, letterSpacing: 0.6)),
                  const SizedBox(height: 3),
                  Text(method.accountTitle, style: const TextStyle(color: ink, fontSize: 13)),
                ],
              ),
            ),
          ),
        ),
        Positioned(
          left: 16,
          bottom: 0,
          child: Row(
            children: [
              _action(context, Icons.copy_rounded, 'Copy number', () => _copy(context)),
              if (method.qrUrl != null) ...[const SizedBox(width: 10), _action(context, Icons.qr_code_2_rounded, 'Show QR code', () => _showQr(context))],
            ],
          ),
        ),
      ],
    );
  }

  Widget _action(BuildContext context, IconData icon, String tooltip, VoidCallback onTap) => Material(
    color: Color.lerp(color, AppColors.primaryDark, 0.55),
    shape: const CircleBorder(),
    child: IconButton(tooltip: tooltip, onPressed: onTap, icon: Icon(icon, color: Colors.white, size: 20)),
  );
}

/// The faint circles on a card's face.
class _CardCircles extends CustomPainter {
  const _CardCircles();

  @override
  void paint(Canvas canvas, Size size) {
    final light = Paint()..color = Colors.white.withValues(alpha: 0.16);
    canvas.drawCircle(Offset(size.width * 0.3, size.height * 1.05), size.height * 0.95, light);
    canvas.drawCircle(Offset(size.width, size.height), size.height * 0.55, light);
  }

  @override
  bool shouldRepaint(_CardCircles old) => false;
}

/// Drag the knob to the end to go on. Screen readers get it as a button.
class SlideToConfirm extends StatefulWidget {
  const SlideToConfirm({super.key, required this.label, required this.onConfirmed, this.busy = false});
  final String label;

  /// Null disables it.
  final VoidCallback? onConfirmed;
  final bool busy;

  @override
  State<SlideToConfirm> createState() => _SlideToConfirmState();
}

class _SlideToConfirmState extends State<SlideToConfirm> {
  static const _knob = 54.0;
  double _at = 0; // 0 to 1
  bool _dragging = false;

  @override
  Widget build(BuildContext context) {
    final enabled = widget.onConfirmed != null && !widget.busy;
    return Semantics(
      button: true,
      enabled: enabled,
      label: widget.label,
      onTap: enabled ? widget.onConfirmed : null,
      excludeSemantics: true,
      child: Opacity(
        opacity: widget.onConfirmed == null ? 0.45 : 1,
        // No LayoutBuilder: PaymentScaffold's sheet measures its children first.
        child: GestureDetector(
          onHorizontalDragStart: enabled ? (_) => setState(() => _dragging = true) : null,
          onHorizontalDragUpdate: enabled ? (d) => setState(() => _at = (_at + d.delta.dx / (context.size!.width - _knob - 10)).clamp(0.0, 1.0)) : null,
          onHorizontalDragEnd: enabled
              ? (_) {
                  final done = _at > 0.85;
                  _release();
                  if (done) widget.onConfirmed!();
                }
              : null,
          onHorizontalDragCancel: enabled ? _release : null,
          child: Container(
            height: _knob + 10,
            padding: const EdgeInsets.all(5),
            decoration: BoxDecoration(color: Color.lerp(AppColors.primaryDark, const Color(0xFFEA6E20), _at), borderRadius: BorderRadius.circular(36)),
            child: Stack(
              children: [
                Center(
                  child: Padding(
                    padding: const EdgeInsets.symmetric(horizontal: _knob + 8),
                    child: Opacity(
                      opacity: 1 - _at,
                      child: FittedBox(
                        fit: BoxFit.scaleDown,
                        child: Text(widget.busy ? 'Uploading…' : widget.label, style: AppTextStyles.button().copyWith(fontSize: 15)),
                      ),
                    ),
                  ),
                ),
                AnimatedAlign(
                  duration: Duration(milliseconds: _dragging ? 0 : 280),
                  curve: Curves.easeOutCubic,
                  alignment: Alignment(-1 + 2 * _at, 0),
                  child: Container(
                    width: _knob,
                    height: _knob,
                    decoration: const BoxDecoration(color: Colors.white, shape: BoxShape.circle),
                    child: widget.busy
                        ? const Padding(padding: EdgeInsets.all(16), child: CircularProgressIndicator(strokeWidth: 2.4, color: AppColors.primaryDark))
                        : const Icon(Icons.keyboard_double_arrow_right_rounded, color: AppColors.primaryDark),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  void _release() => setState(() {
    _dragging = false;
    _at = 0;
  });
}

/// Rounded tabs with a white pill behind the chosen one.
class PaymentSegments extends StatelessWidget {
  const PaymentSegments({super.key, required this.labels, required this.selected, required this.onSelect});
  final List<String> labels;
  final int selected;
  final ValueChanged<int> onSelect;

  @override
  Widget build(BuildContext context) {
    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      child: Container(
        padding: const EdgeInsets.all(4),
        decoration: BoxDecoration(color: AppColors.progressTrack, borderRadius: BorderRadius.circular(24)),
        child: Row(
          children: [
            for (final (i, label) in labels.indexed)
              Semantics(
                button: true,
                selected: i == selected,
                child: GestureDetector(
                  behavior: HitTestBehavior.opaque,
                  onTap: () => onSelect(i),
                  child: AnimatedContainer(
                    duration: const Duration(milliseconds: 260),
                    curve: Motion.easeOut,
                    padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 11),
                    decoration: BoxDecoration(color: i == selected ? Colors.white : Colors.white.withValues(alpha: 0), borderRadius: BorderRadius.circular(20)),
                    child: Text(label, style: TextStyle(fontSize: 13, color: AppColors.textDark, fontWeight: i == selected ? FontWeight.w700 : FontWeight.w500)),
                  ),
                ),
              ),
          ],
        ),
      ),
    );
  }
}

/// Full-screen result: a tick that draws itself, the amount and one line.
class PaymentResult extends StatelessWidget {
  const PaymentResult({super.key, required this.amountPkr, required this.title, required this.text, required this.onClose, this.action});
  final int amountPkr;
  final String title;
  final String text;
  final VoidCallback onClose;
  final Widget? action;

  @override
  Widget build(BuildContext context) {
    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: SystemUiOverlayStyle.light,
      child: Scaffold(
        backgroundColor: const Color(0xFFB6490A),
        body: Semantics(
          button: true,
          label: 'Close',
          child: GestureDetector(
            behavior: HitTestBehavior.opaque,
            onTap: onClose,
            child: SafeArea(
              child: Padding(
                padding: const EdgeInsets.fromLTRB(32, 24, 32, 28),
                child: Column(
                  children: [
                    const Spacer(),
                    TweenAnimationBuilder<double>(
                      tween: Tween(begin: 0, end: 1),
                      duration: Duration(milliseconds: Motion.reduced(context) ? 0 : 700),
                      curve: Curves.easeOutCubic,
                      builder: (_, t, __) => CustomPaint(size: const Size(72, 56), painter: _Tick(t)),
                    ),
                    const SizedBox(height: 26),
                    ...cascade([
                      BigAmount(amountPkr, size: 46),
                      const SizedBox(height: 12),
                      Text(title, textAlign: TextAlign.center, style: AppTextStyles.heading(size: 24).copyWith(color: Colors.white)),
                      const SizedBox(height: 8),
                      Text(text, textAlign: TextAlign.center, style: AppTextStyles.body(color: Colors.white)),
                    ], start: 3),
                    const Spacer(),
                    if (action != null) ...[action!, const SizedBox(height: 18)],
                    Text('Tap anywhere to close', style: AppTextStyles.body(size: 13, color: Colors.white.withValues(alpha: 0.85))),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _Tick extends CustomPainter {
  _Tick(this.t);
  final double t;

  @override
  void paint(Canvas canvas, Size size) {
    final path = Path()
      ..moveTo(size.width * 0.06, size.height * 0.55)
      ..lineTo(size.width * 0.36, size.height * 0.92)
      ..lineTo(size.width * 0.94, size.height * 0.06);
    final metric = path.computeMetrics().first;
    canvas.drawPath(
      metric.extractPath(0, metric.length * math.min(1, t)),
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = 8
        ..strokeCap = StrokeCap.round
        ..strokeJoin = StrokeJoin.round
        ..color = Colors.white,
    );
  }

  @override
  bool shouldRepaint(_Tick old) => old.t != t;
}
