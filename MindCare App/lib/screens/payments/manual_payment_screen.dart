import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:image_picker/image_picker.dart';

import '../../core/services/api_client.dart';
import '../../core/services/payments_api.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/date_labels.dart';
import '../../main.dart';
import '../../models/payment_data.dart';
import '../../widgets/common/skeleton.dart';
import '../../widgets/payments/payment_widgets.dart';
import '../../widgets/wellness/wellness_widgets.dart' show WellnessError;
import 'receipt_screen.dart';

/// A picked screenshot: its bytes and file name.
typedef PickedProof = ({List<int> bytes, String name});

/// "How to pay" for one session: pay outside the app with the reference
/// code, upload the screenshot, then wait for an admin to confirm it.
class ManualPaymentScreen extends StatefulWidget {
  const ManualPaymentScreen({super.key, required this.sessionId, this.startsAt, this.api, this.pickProof});
  final int sessionId;
  final DateTime? startsAt;
  final PaymentsApi? api;

  /// For tests: replaces the gallery picker.
  final Future<PickedProof?> Function()? pickProof;

  @override
  State<ManualPaymentScreen> createState() => _ManualPaymentScreenState();
}

class _ManualPaymentScreenState extends State<ManualPaymentScreen> {
  late final PaymentsApi _api = widget.api ?? PaymentsApi();
  ManualPayment? _p;
  ApiException? _error;
  bool _uploading = false;
  String? _uploadError;
  int _method = 0;

  /// The screenshot just went up: show the result until it is tapped away.
  bool _justSent = false;

  static const _maxBytes = 5 * 1024 * 1024;
  static final _allowed = RegExp(r'\.(jpe?g|png|webp)$', caseSensitive: false);

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final p = await _api.startManual(widget.sessionId);
      if (mounted) {
        setState(() {
          _p = p;
          _error = null;
        });
      }
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e);
    }
  }

  Future<PickedProof?> _pickFromGallery() async {
    final file = await ImagePicker().pickImage(source: ImageSource.gallery);
    if (file == null) return null;
    return (bytes: await file.readAsBytes(), name: file.name.isEmpty ? 'screenshot.jpg' : file.name);
  }

  Future<void> _upload() async {
    final picked = await (widget.pickProof ?? _pickFromGallery)();
    if (picked == null || !mounted) return;
    // Names without an extension are left to the backend, which checks the content.
    final hasExtension = RegExp(r'\.[A-Za-z0-9]+$').hasMatch(picked.name);
    if (hasExtension && !_allowed.hasMatch(picked.name)) return setState(() => _uploadError = 'Choose a JPG, PNG or WEBP screenshot.');
    if (picked.bytes.length > _maxBytes) return setState(() => _uploadError = 'The screenshot must be 5 MB or smaller.');
    setState(() {
      _uploading = true;
      _uploadError = null;
    });
    try {
      final p = await _api.uploadProof(_p!.id, picked.bytes, picked.name);
      if (mounted) {
        setState(() {
          _p = p;
          _justSent = true;
        });
      }
    } on ApiException catch (e) {
      if (mounted) setState(() => _uploadError = e.fieldErrors['proof'] ?? e.message);
    } finally {
      if (mounted) setState(() => _uploading = false);
    }
  }

  void _copyReference(String code) {
    Clipboard.setData(ClipboardData(text: code));
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(const SnackBar(content: Text('Reference code copied.')));
  }

  @override
  Widget build(BuildContext context) {
    final p = _p;
    if (p != null && p.isPaid) {
      return PaymentResult(
        amountPkr: p.amountPkr,
        title: 'Paid',
        text: 'Thank you. Your session is paid and your video link is ready on the session.',
        onClose: () => Navigator.of(context).maybePop(),
        action: PaymentPill(
          label: 'View receipt',
          icon: Icons.receipt_long_outlined,
          filled: true,
          onTap: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => MobileFrame(child: ReceiptScreen(paymentId: p.id, api: _api)))),
        ),
      );
    }
    if (p != null && _justSent) {
      return PaymentResult(
        amountPkr: p.amountPkr,
        title: 'Screenshot sent',
        text: "Our team now checks your payment. We'll notify you once it's confirmed.",
        onClose: () => setState(() => _justSent = false),
      );
    }

    return PaymentScaffold(
      title: p != null && p.isWaiting ? 'Your payment' : 'How to pay',
      onRefresh: _load,
      header: p != null
          ? _header(p)
          : [
              if (_error != null)
                Text("This payment couldn't be opened.", style: AppTextStyles.body(color: Colors.white))
              else
                const Shimmer(
                  base: Shimmer.darkBase,
                  highlight: Shimmer.darkHighlight,
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      SkeletonBox(width: 170, height: 14),
                      SizedBox(height: 14),
                      SkeletonBox(width: 210, height: 44, radius: 12),
                      SizedBox(height: 20),
                      SkeletonBox(height: 76, radius: 22),
                    ],
                  ),
                ),
            ],
      sheet: [
        if (p == null && _error != null)
          WellnessError(message: _error!.message, sessionExpired: _error!.isSessionExpired, onRetry: _load)
        else if (p == null)
          const Shimmer(
            child: Column(
              children: [
                SkeletonBox(height: 44, radius: 24),
                SizedBox(height: 16),
                SkeletonBox(height: 164, radius: 24),
                SizedBox(height: 28),
                SkeletonBox(height: 64, radius: 36),
              ],
            ),
          )
        else if (p.isWaiting)
          ..._waiting(p)
        else
          ..._howToPay(p),
      ],
    );
  }

  List<Widget> _header(ManualPayment p) {
    final faint = AppTextStyles.body(size: 14, color: Colors.white.withValues(alpha: 0.8));
    return [
      Text(
        widget.startsAt == null ? 'For your session' : 'Session on ${DateLabels.long(widget.startsAt!)}, ${DateLabels.time(widget.startsAt!)}',
        style: faint,
      ),
      const SizedBox(height: 6),
      BigAmount(p.amountPkr, size: 48),
      if (p.discountPkr > 0) Text('Includes a ${pkr(p.discountPkr)} discount', style: faint.copyWith(fontSize: 12)),
      const SizedBox(height: 18),
      Container(
        width: double.infinity,
        padding: const EdgeInsets.fromLTRB(16, 12, 8, 14),
        decoration: BoxDecoration(color: Colors.white.withValues(alpha: 0.11), borderRadius: BorderRadius.circular(22)),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text('Reference code', style: faint.copyWith(fontSize: 12)),
                      const SizedBox(height: 2),
                      SelectableText(p.referenceCode, style: const TextStyle(color: Colors.white, fontSize: 18, fontWeight: FontWeight.w800, letterSpacing: 0.5)),
                    ],
                  ),
                ),
                IconButton(
                  tooltip: 'Copy reference code',
                  onPressed: () => _copyReference(p.referenceCode),
                  icon: const Icon(Icons.copy_rounded, color: Colors.white, size: 20),
                ),
              ],
            ),
            const SizedBox(height: 4),
            Padding(
              padding: const EdgeInsets.only(right: 8),
              child: Text('Write it in the note of your transfer, so we can match your payment.', style: faint.copyWith(fontSize: 12)),
            ),
          ],
        ),
      ),
    ];
  }

  Widget _uploadErrorText() => Padding(
    padding: const EdgeInsets.only(bottom: 12),
    child: Text(_uploadError!, textAlign: TextAlign.center, style: const TextStyle(color: AppColors.sos, fontSize: 13, fontWeight: FontWeight.w600)),
  );

  List<Widget> _howToPay(ManualPayment p) {
    final available = p.methods.isNotEmpty;
    final at = available ? _method.clamp(0, p.methods.length - 1) : 0;
    return [
      if (p.wasRejected) ...[
        Container(
          padding: const EdgeInsets.all(14),
          decoration: BoxDecoration(color: AppColors.insightBoltBg, borderRadius: BorderRadius.circular(18)),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Icon(Icons.info_outline, size: 18, color: AppColors.sos),
              const SizedBox(width: 10),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text("We couldn't confirm your payment", style: TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark)),
                    const SizedBox(height: 2),
                    Text(rejectionReasonLabel(p.rejectionReason), style: AppTextStyles.body(size: 13, color: AppColors.textDark)),
                  ],
                ),
              ),
            ],
          ),
        ),
        const SizedBox(height: 16),
      ],
      if (!available)
        Text("Online payment isn't available right now.", textAlign: TextAlign.center, style: AppTextStyles.body())
      else ...[
        Center(
          child: PaymentSegments(labels: [for (final m in p.methods) m.kindLabel], selected: at, onSelect: (i) => setState(() => _method = i)),
        ),
        const SizedBox(height: 16),
        AnimatedSwitcher(
          duration: const Duration(milliseconds: 320),
          child: PayMethodCard(key: ValueKey(p.methods[at].id), method: p.methods[at], color: paymentCardColors[at % paymentCardColors.length]),
        ),
        const SizedBox(height: 18),
        for (final (i, step) in [
          'Send ${pkr(p.amountPkr)} from your own JazzCash, bank or Raast app.',
          'Put the reference code in the note.',
          'Take a screenshot of the payment and upload it here.',
        ].indexed)
          Padding(
            padding: const EdgeInsets.only(bottom: 10),
            child: Row(
              children: [
                Container(
                  width: 26,
                  height: 26,
                  alignment: Alignment.center,
                  decoration: const BoxDecoration(color: AppColors.chipUnselected, shape: BoxShape.circle),
                  child: Text('${i + 1}', style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: AppColors.textDark)),
                ),
                const SizedBox(width: 12),
                Expanded(child: Text(step, style: AppTextStyles.body(size: 13, color: AppColors.textDark))),
              ],
            ),
          ),
      ],
      const SizedBox(height: 14),
      if (_uploadError != null) _uploadErrorText(),
      SlideToConfirm(
        label: p.wasRejected ? "Slide to upload again" : "I've paid, slide to upload",
        busy: _uploading,
        onConfirmed: available ? _upload : null,
      ),
      // The same thing with a tap, for anyone who can't slide.
      TextButton(
        onPressed: available && !_uploading ? _upload : null,
        child: Text(p.wasRejected ? 'Or tap to upload again' : 'Or tap to upload the screenshot', style: const TextStyle(color: AppColors.textDark, fontWeight: FontWeight.w600)),
      ),
      Text('JPG, PNG or WEBP, up to 5 MB.', textAlign: TextAlign.center, style: AppTextStyles.body(size: 12)),
    ];
  }

  List<Widget> _waiting(ManualPayment p) => [
    Container(
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(color: AppColors.infoBoxBackground, borderRadius: BorderRadius.circular(24)),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Icon(Icons.hourglass_top, color: AppColors.infoBoxText),
          const SizedBox(height: 10),
          Text('Waiting for confirmation', style: AppTextStyles.heading(size: 24)),
          const SizedBox(height: 6),
          const Text(
            "We've got your screenshot. Our team checks the payment and confirms it, usually within a few hours. "
            "We'll send you a notification. Your video link appears once it's confirmed.",
            style: TextStyle(fontSize: 13, color: AppColors.infoBoxText, height: 1.4),
          ),
        ],
      ),
    ),
    const SizedBox(height: 18),
    if (_uploadError != null) _uploadErrorText(),
    OutlinedButton.icon(
      onPressed: _uploading ? null : _upload,
      icon: const Icon(Icons.swap_horiz, color: AppColors.textDark),
      label: Text(_uploading ? 'Uploading…' : 'Replace the screenshot', style: const TextStyle(color: AppColors.textDark)),
      style: OutlinedButton.styleFrom(
        side: const BorderSide(color: AppColors.border),
        minimumSize: const Size.fromHeight(52),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(26)),
      ),
    ),
  ];
}
