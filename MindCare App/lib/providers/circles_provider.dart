import 'package:flutter/material.dart';

import '../core/services/api_client.dart';
import '../core/services/community_api.dart';
import '../models/community_data.dart';
import 'motivation_provider.dart' show Loadable;

/// Circles tab: creator status / ban (me/), discover, my circles and the feed.
/// Screens for one circle, post or activity call [api] directly.
class CirclesProvider extends ChangeNotifier {
  CirclesProvider([CommunityApi? api]) : api = api ?? CommunityApi();

  final CommunityApi api;

  Loadable<CommunityMe> me = const Loadable();
  Loadable<List<Post>> feed = const Loadable();
  Loadable<List<Circle>> mine = const Loadable();
  Loadable<List<Circle>> discover = const Loadable();

  String search = '';
  CircleTopic? topic;
  int _discoverRequest = 0;

  Future<void> loadMe() async {
    me = Loadable(data: me.data, loading: true);
    notifyListeners();
    try {
      me = Loadable(data: await api.me());
    } on ApiException catch (e) {
      me = Loadable(data: me.data, error: e.message, sessionExpired: e.isSessionExpired);
    }
    notifyListeners();
  }

  int _feedPage = 1;
  bool feedHasMore = false;
  bool _loadingMoreFeed = false;

  Future<void> loadFeed() => _load(() async {
        final page = await api.feed();
        _feedPage = 1;
        feedHasMore = page.hasMore;
        return page.items;
      }, (v) => feed = v, feed);

  Future<void> loadMoreFeed() async {
    final current = feed.data;
    if (current == null || !feedHasMore || _loadingMoreFeed || feed.loading) return;
    _loadingMoreFeed = true;
    try {
      final page = await api.feed(page: _feedPage + 1);
      final seen = {for (final p in feed.data ?? const <Post>[]) p.id};
      feed = Loadable(data: [...?feed.data, ...page.items.where((p) => !seen.contains(p.id))]);
      _feedPage++;
      feedHasMore = page.hasMore;
      notifyListeners();
    } on ApiException catch (_) {
      // Scrolling again retries.
    } finally {
      _loadingMoreFeed = false;
    }
  }

  Future<void> loadMine() => _load(() async => (await api.circles(joined: true)).items, (v) => mine = v, mine);

  Future<void> loadDiscover({String? search, CircleTopic? topic, bool clearTopic = false}) async {
    if (search != null) this.search = search;
    if (topic != null || clearTopic) this.topic = topic;
    final request = ++_discoverRequest;
    discover = const Loadable(loading: true);
    notifyListeners();
    try {
      final page = await api.circles(search: this.search, topic: this.topic);
      if (request != _discoverRequest) return; // a newer search won
      discover = Loadable(data: page.items);
    } on ApiException catch (e) {
      if (request != _discoverRequest) return;
      discover = Loadable(error: e.message, sessionExpired: e.isSessionExpired);
    }
    notifyListeners();
  }

  Future<void> refreshAll() => Future.wait([loadMe(), loadFeed(), loadMine(), loadDiscover()]);

  void ensureLoaded() {
    if (!me.hasData && !me.loading) refreshAll();
  }

  Future<void> _load<T>(Future<T> Function() fetch, void Function(Loadable<T>) set, Loadable<T> current) async {
    set(Loadable(data: current.data, loading: true));
    notifyListeners();
    try {
      set(Loadable(data: await fetch()));
    } on ApiException catch (e) {
      set(Loadable(data: current.data, error: e.message, sessionExpired: e.isSessionExpired));
    }
    notifyListeners();
  }

  /// Keeps a post the same everywhere it's shown after a reaction or comment.
  void replacePost(Post post) {
    final list = feed.data;
    if (list == null) return;
    feed = Loadable(data: [for (final p in list) p.id == post.id ? post : p]);
    notifyListeners();
  }

  void removePost(int id) {
    final list = feed.data;
    if (list == null) return;
    feed = Loadable(data: list.where((p) => p.id != id).toList());
    notifyListeners();
  }

  /// Forget everything on sign-out.
  void reset() {
    me = const Loadable();
    feed = const Loadable();
    mine = const Loadable();
    discover = const Loadable();
    search = '';
    topic = null;
    _discoverRequest++;
    notifyListeners();
  }
}
