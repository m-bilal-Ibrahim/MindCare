import 'dart:async';

import 'package:flutter/material.dart';

import '../../core/services/api_client.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import 'skeleton.dart';

/// Loads something from the backend and shows loading, error (with retry)
/// or [builder]. The server can take ~50 s to wake, so a slow load says so.
/// Give it a new [Key] to load again.
class AsyncView<T> extends StatefulWidget {
  const AsyncView({super.key, required this.load, required this.builder});

  final Future<T> Function() load;
  final Widget Function(BuildContext context, T data, Future<void> Function() reload) builder;

  @override
  State<AsyncView<T>> createState() => _AsyncViewState<T>();
}

class _AsyncViewState<T> extends State<AsyncView<T>> {
  T? _data;
  bool _loaded = false;
  String? _error;
  bool _slow = false;
  Timer? _slowTimer;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _slowTimer?.cancel();
    super.dispose();
  }

  /// Keeps what's on screen while refreshing.
  Future<void> _load() async {
    _slowTimer?.cancel();
    _slowTimer = Timer(const Duration(seconds: 6), () {
      if (mounted) setState(() => _slow = true);
    });
    if (_error != null) setState(() => _error = null);
    try {
      // First visit: show the last good answers while the fresh ones load.
      if (!_loaded) {
        T? cached;
        final hit = await ApiClient.instance.fromCache(() async => cached = await widget.load());
        if (!mounted) return;
        if (hit) {
          setState(() {
            _data = cached;
            _loaded = true;
          });
        }
      }
      final data = await widget.load();
      if (!mounted) return;
      setState(() {
        _data = data;
        _loaded = true;
        _error = null;
      });
    } on ApiException catch (e) {
      _fail(e.message);
    } catch (_) {
      _fail('Something went wrong. Please try again.');
    } finally {
      _slowTimer?.cancel();
      _slow = false;
    }
  }

  /// A failed refresh leaves the content on screen and says why.
  void _fail(String message) {
    if (!mounted) return;
    if (_loaded) {
      ScaffoldMessenger.maybeOf(context)?.showSnackBar(SnackBar(content: Text(message)));
    } else {
      setState(() => _error = message);
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_error != null) return MessageView(text: _error!, icon: Icons.cloud_off_outlined, actionLabel: 'Try again', onAction: _load);
    if (!_loaded) {
      return Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Shimmer(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  SkeletonBox(height: 64, radius: 18),
                  SizedBox(height: 12),
                  SkeletonBox(height: 64, radius: 18),
                  SizedBox(height: 12),
                  SkeletonBox(height: 64, radius: 18),
                ],
              ),
            ),
            if (_slow) ...[
              const SizedBox(height: 12),
              Text('Waking up the MindCare server. This can take up to a minute.', textAlign: TextAlign.center, style: AppTextStyles.body(size: 13)),
            ],
          ],
        ),
      );
    }
    return widget.builder(context, _data as T, _load);
  }
}

/// An empty or error state: an icon, a sentence and an optional button.
class MessageView extends StatelessWidget {
  const MessageView({super.key, required this.text, this.icon = Icons.inbox_outlined, this.actionLabel, this.onAction});

  final String text;
  final IconData icon;
  final String? actionLabel;
  final VoidCallback? onAction;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.all(24),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 30, color: AppColors.textMuted),
          const SizedBox(height: 10),
          Text(text, textAlign: TextAlign.center, style: AppTextStyles.body(size: 14)),
          if (actionLabel != null) TextButton(onPressed: onAction, child: Text(actionLabel!, style: const TextStyle(color: AppColors.textDark, fontWeight: FontWeight.w700))),
        ],
      ),
    );
  }
}
