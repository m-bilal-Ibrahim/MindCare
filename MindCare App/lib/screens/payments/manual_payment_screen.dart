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
import '../../widgets/common/primary_button.dart';
import '../../widgets/common/skeleton.dart';
import '../../widgets/profile/profile_widgets.dart' show ProfileFormSkeleton, ProfileTopBar;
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
      if (mounted) setState(() => _p = p);
    } on ApiException catch (e) {
      if (mounted) setState(() => _uploadError = e.fieldErrors['proof'] ?? e.message);
    } finally {
      if (mounted) setState(() => _uploading = false);
    }
  }

  void _copy(String text, String what) {
    Clipboard.setData(ClipboardData(text: text));
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(SnackBar(content: Text('$what copied.')));
  }

  @override
  Widget build(BuildContext context) {
    final p = _p;
    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: RefreshIndicator(
          color: AppColors.progressActive,
          onRefresh: _load,
          child: ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.fromLTRB(24, 8, 24, 32),
            children: [
              const ProfileTopBar(label: 'PAY FOR YOUR SESSION'),
              const SizedBox(height: 8),
              if (p == null && _error != null)
                WellnessError(message: _error!.message, sessionExpired: _error!.isSessionExpired, onRetry: _load)
              else if (p == null)
                const ProfileFormSkeleton(fields: 4, withPhoto: false)
              else if (p.isPaid)
                ..._paid(p)
              else if (p.isWaiting)
                ..._waiting(p)
              else
                ..._howToPay(p),
            ],
          ),
        ),
      ),
    );
  }

  Widget _amountCard(ManualPayment p) {
    return Container(
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(20)),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text('AMOUNT', style: AppTextStyles.label()),
          const SizedBox(height: 4),
          Text(pkr(p.amountPkr), style: AppTextStyles.heading(size: 30)),
          if (p.discountPkr > 0) Text('Includes a ${pkr(p.discountPkr)} discount', style: AppTextStyles.body(size: 12)),
          if (widget.startsAt != null)
            Text('Session on ${DateLabels.long(widget.startsAt!)}, ${DateLabels.time(widget.startsAt!)}', style: AppTextStyles.body(size: 13)),
          const Divider(height: 26, color: AppColors.border),
          Text('REFERENCE CODE', style: AppTextStyles.label()),
          const SizedBox(height: 4),
          Row(
            children: [
              Expanded(child: SelectableText(p.referenceCode, style: AppTextStyles.heading(size: 22))),
              TextButton.icon(
                onPressed: () => _copy(p.referenceCode, 'Reference code'),
                icon: const Icon(Icons.copy, size: 16, color: AppColors.textDark),
                label: const Text('Copy', style: TextStyle(color: AppColors.textDark)),
              ),
            ],
          ),
          Text(
            'Write this code in the note or reference of your transfer, so we can match your payment.',
            style: AppTextStyles.body(size: 12),
          ),
        ],
      ),
    );
  }

  List<Widget> _howToPay(ManualPayment p) {
    return [
      Text('How to pay', style: AppTextStyles.heading(size: 28)),
      const SizedBox(height: 6),
      Text(
        'Send the amount with any method below from your own JazzCash, bank or Raast app. Then upload a screenshot of the payment.',
        style: AppTextStyles.body(),
      ),
      if (p.wasRejected) ...[
        const SizedBox(height: 16),
        Container(
          padding: const EdgeInsets.all(14),
          decoration: BoxDecoration(color: AppColors.insightBoltBg, borderRadius: BorderRadius.circular(16)),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Icon(Icons.info_outline, size: 18, color: AppColors.sos),
              const SizedBox(width: 10),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('We couldn\'t confirm your payment', style: TextStyle(fontWeight: FontWeight.w700, color: AppColors.textDark)),
                    const SizedBox(height: 2),
                    Text(rejectionReasonLabel(p.rejectionReason), style: AppTextStyles.body(size: 13, color: AppColors.textDark)),
                  ],
                ),
              ),
            ],
          ),
        ),
      ],
      const SizedBox(height: 16),
      _amountCard(p),
      const SizedBox(height: 22),
      Text('PAY WITH', style: AppTextStyles.label()),
      const SizedBox(height: 10),
      if (p.methods.isEmpty)
        Text("Online payment isn't available right now.", style: AppTextStyles.body(size: 13))
      else
        for (final m in p.methods) _MethodCard(method: m, onCopy: () => _copy(m.accountNumber, '${m.kindLabel} number')),
      const SizedBox(height: 18),
      if (_uploadError != null)
        Padding(padding: const EdgeInsets.only(bottom: 10), child: Text(_uploadError!, style: const TextStyle(color: AppColors.sos, fontSize: 13))),
      PrimaryButton(
        label: p.wasRejected ? 'Upload again' : 'Upload screenshot',
        icon: Icons.upload_outlined,
        loading: _uploading,
        onPressed: p.methods.isEmpty ? null : _upload,
      ),
      const SizedBox(height: 8),
      Text('JPG, PNG or WEBP, up to 5 MB.', textAlign: TextAlign.center, style: AppTextStyles.body(size: 12)),
    ];
  }

  List<Widget> _waiting(ManualPayment p) {
    return [
      Container(
        padding: const EdgeInsets.all(20),
        decoration: BoxDecoration(color: AppColors.infoBoxBackground, borderRadius: BorderRadius.circular(22)),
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
      const SizedBox(height: 16),
      _amountCard(p),
      const SizedBox(height: 16),
      if (_uploadError != null)
        Padding(padding: const EdgeInsets.only(bottom: 10), child: Text(_uploadError!, style: const TextStyle(color: AppColors.sos, fontSize: 13))),
      OutlinedButton.icon(
        onPressed: _uploading ? null : _upload,
        icon: const Icon(Icons.swap_horiz, color: AppColors.textDark),
        label: Text(_uploading ? 'Uploading…' : 'Replace the screenshot', style: const TextStyle(color: AppColors.textDark)),
        style: OutlinedButton.styleFrom(
          side: const BorderSide(color: AppColors.border),
          minimumSize: const Size.fromHeight(48),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
        ),
      ),
    ];
  }

  List<Widget> _paid(ManualPayment p) {
    return [
      Container(
        padding: const EdgeInsets.all(20),
        decoration: BoxDecoration(color: AppColors.chipUnselected, borderRadius: BorderRadius.circular(22)),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Icon(Icons.check_circle_outline, color: AppColors.chipSelected),
            const SizedBox(height: 10),
            Text('Paid', style: AppTextStyles.heading(size: 24)),
            Text('Thank you. Your session is paid and your video link is ready on the session.', style: AppTextStyles.body(size: 13)),
          ],
        ),
      ),
      const SizedBox(height: 16),
      PrimaryButton(
        label: 'View receipt',
        icon: Icons.receipt_long_outlined,
        onPressed: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => MobileFrame(child: ReceiptScreen(paymentId: p.id, api: _api)))),
      ),
    ];
  }
}

class _MethodCard extends StatelessWidget {
  const _MethodCard({required this.method, required this.onCopy});
  final PayMethod method;
  final VoidCallback onCopy;

  @override
  Widget build(BuildContext context) {
    final m = method;
    return Container(
      margin: const EdgeInsets.only(bottom: 12),
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(20)),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(child: Text(m.kindLabel, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15, color: AppColors.textDark))),
              if (m.isDemo)
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                  decoration: BoxDecoration(color: AppColors.insightSunBg, borderRadius: BorderRadius.circular(10)),
                  child: const Text('Demo, no real money', style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700, color: AppColors.textDark)),
                ),
            ],
          ),
          const SizedBox(height: 8),
          Text(m.accountTitle, style: AppTextStyles.body(size: 13)),
          Row(
            children: [
              Expanded(child: SelectableText(m.accountNumber, style: AppTextStyles.body(size: 16, color: AppColors.textDark, weight: FontWeight.w600))),
              IconButton(tooltip: 'Copy number', onPressed: onCopy, icon: const Icon(Icons.copy, size: 18, color: AppColors.textMuted)),
            ],
          ),
          if (m.qrUrl != null) ...[
            const SizedBox(height: 8),
            Center(
              child: ClipRRect(
                borderRadius: BorderRadius.circular(12),
                child: SizedBox.square(
                  dimension: 180,
                  child: Image.network(
                    m.qrUrl!,
                    fit: BoxFit.contain,
                    semanticLabel: '${m.kindLabel} QR code',
                    loadingBuilder: skeletonWhileLoading,
                    errorBuilder: (_, __, ___) => Center(
                      child: Text('Pull down to refresh the QR code.', textAlign: TextAlign.center, style: AppTextStyles.body(size: 12)),
                    ),
                  ),
                ),
              ),
            ),
          ],
        ],
      ),
    );
  }
}
