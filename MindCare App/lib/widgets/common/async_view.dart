import 'package:flutter/material.dart';

import '../../core/services/api_client.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../motion/motion.dart';
import 'page_skeletons.dart';

/// Loads something from the backend and shows loading, error (with retry)
/// or [builder]. The server can take ~50 s to wake, so a slow load says so.
/// Give it a new [Key] to load again.
class AsyncView<T> extends StatefulWidget {
  const AsyncView({super.key, required this.load, required this.builder, this.skeleton = const ListSkeleton(), this.page = false, this.title});

  final Future<T> Function() load;
  final Widget Function(BuildContext context, T data, Future<void> Function() reload) builder;

  /// Shown while loading, in the shape of what [builder] draws.
  final Widget skeleton;

  /// True when [builder] draws the whole page: loading and errors then get
  /// a page of their own, with a way back and the [title].
  final bool page;
  final String? title;

  @override
  State<AsyncView<T>> createState() => _AsyncViewState<T>();
}

class _AsyncViewState<T> extends State<AsyncView<T>> {
  T? _data;
  bool _loaded = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  /// Keeps what's on screen while refreshing.
  Future<void> _load() async {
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
    if (_error != null || !_loaded) {
      final state = _error != null
          ? MessageView(text: _error!, icon: Icons.cloud_off_outlined, actionLabel: 'Try again', onAction: _load)
          : Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [widget.skeleton, const SlowServerNote()]);
      if (widget.page) return AsyncPage(title: widget.title, children: [state]);
      return SingleChildScrollView(padding: const EdgeInsets.all(20), child: state);
    }
    return widget.builder(context, _data as T, _load);
  }
}

/// A page with a back button and a small title over a scrolling list.
class AsyncPage extends StatelessWidget {
  const AsyncPage({super.key, required this.children, this.title});
  final List<Widget> children;

  /// Null on a main tab, which has a heading of its own.
  final String? title;

  @override
  Widget build(BuildContext context) => Scaffold(
        backgroundColor: AppColors.background,
        body: SafeArea(
          child: ListView(
            padding: EdgeInsets.fromLTRB(24, title == null ? 16 : 8, 24, 30),
            children: [
              if (title != null) ...[
                Row(
                  children: [
                    IconButton(
                      tooltip: 'Back',
                      onPressed: () => Navigator.of(context).maybePop(),
                      icon: const Icon(Icons.chevron_left, color: AppColors.textDark),
                    ),
                    Expanded(
                      child: Text(
                        title!,
                        textAlign: TextAlign.center,
                        style: const TextStyle(letterSpacing: 1, color: AppColors.textLabel, fontWeight: FontWeight.w600, fontSize: 12),
                      ),
                    ),
                    const SizedBox(width: 48),
                  ],
                ),
                const SizedBox(height: 12),
              ],
              ...children,
            ],
          ),
        ),
      );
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
          FloatBob(distance: 4, child: Icon(icon, size: 30, color: AppColors.progressActive)),
          const SizedBox(height: 10),
          Text(text, textAlign: TextAlign.center, style: AppTextStyles.body(size: 14)),
          if (actionLabel != null) TextButton(onPressed: onAction, child: Text(actionLabel!, style: const TextStyle(color: AppColors.textDark, fontWeight: FontWeight.w700))),
        ],
      ),
    );
  }
}
