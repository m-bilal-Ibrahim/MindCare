import 'package:flutter/material.dart';

/// Infinite scroll: asks for the next page as the list nears its end. The
/// callback must ignore calls while it is already loading.
class LoadMore extends StatelessWidget {
  const LoadMore({super.key, required this.onLoadMore, required this.child});

  final VoidCallback onLoadMore;
  final Widget child;

  @override
  Widget build(BuildContext context) => NotificationListener<ScrollNotification>(
        onNotification: (n) {
          if (n.metrics.axis == Axis.vertical && n.metrics.extentAfter < 300) onLoadMore();
          return false;
        },
        child: child,
      );
}
