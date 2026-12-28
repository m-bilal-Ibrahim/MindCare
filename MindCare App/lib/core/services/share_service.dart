import 'dart:convert';

import 'package:share_plus/share_plus.dart';

/// Thin wrapper around share_plus so the rest of the app doesn't
/// import the package directly, and so share text is composed
/// consistently in one place.
class ShareService {
  ShareService._();
  static final instance = ShareService._();

  Future<void> shareText(String text, {String? subject}) async {
    await Share.share(text, subject: subject);
  }

  /// Offers a JSON document to save or send (the browser downloads it).
  Future<void> shareJson(Object? data, String filename) async {
    final bytes = utf8.encode(const JsonEncoder.withIndent('  ').convert(data));
    await Share.shareXFiles([XFile.fromData(bytes, mimeType: 'application/json', name: filename)], fileNameOverrides: [filename]);
  }
}