import '../services/api_client.dart';
import 'package:flutter/material.dart';
import '../theme/app_colors.dart';

/// Consistent placeholder feedback for features that don't have a
/// full screen built yet. Ensures no button in the app is a silent
/// dead end — every tap gives the person visible confirmation, even
/// before the real destination screen exists.
void showComingSoon(BuildContext context, String feature) {
  ScaffoldMessenger.of(context).hideCurrentSnackBar();
  ScaffoldMessenger.of(context).showSnackBar(
    SnackBar(
      behavior: SnackBarBehavior.floating,
      backgroundColor: AppColors.primaryDark,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
      margin: const EdgeInsets.all(16),
      content: Text('$feature — coming soon', style: const TextStyle(color: Colors.white)),
    ),
  );
}
void showMessage(BuildContext context, String text) {
  ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(text)));
}

/// Runs a backend write. Shows [success] or the backend's message, and
/// returns whether it worked. 401 is handled app-wide.
Future<bool> runAction(BuildContext context, Future<void> Function() action, {String? success}) async {
  final messenger = ScaffoldMessenger.of(context);
  try {
    await action();
  } on ApiException catch (e) {
    final field = e.fieldErrors.isEmpty ? null : e.fieldErrors.values.first;
    messenger.showSnackBar(SnackBar(content: Text(field ?? e.message)));
    return false;
  }
  if (success != null) messenger.showSnackBar(SnackBar(content: Text(success)));
  return true;
}

/// For extras a page can do without: a failure leaves what is there.
Future<void> runQuietly(Future<void> Function() load) async {
  try {
    await load();
  } on ApiException catch (_) {}
}

/// The rows of a list response, paginated or not.
List<Map<String, dynamic>> rowsOf(Object? body) {
  final list = body is Map<String, dynamic> ? body['results'] : body;
  return list is List ? list.whereType<Map<String, dynamic>>().toList() : const [];
}
