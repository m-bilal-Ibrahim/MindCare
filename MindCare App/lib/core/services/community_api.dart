import '../../models/community_data.dart';
import '../../models/profile_data.dart' show City;
import 'api_client.dart';

/// Community support endpoints (/communities/). JSON only.
class CommunityApi {
  CommunityApi([ApiClient? client]) : _api = client ?? ApiClient.instance;

  final ApiClient _api;
  static const _base = '/communities';

  Future<Paged<T>> _page<T>(String path, T Function(Map<String, dynamic>) parse, {Map<String, String> query = const {}, int page = 1}) async {
    final map = await _api.get(path, query: {...query, 'page': '$page'}) as Map<String, dynamic>;
    return Paged(
      items: (map['results'] as List? ?? const []).whereType<Map<String, dynamic>>().map(parse).toList(),
      hasMore: map['next'] != null,
      extra: map,
    );
  }

  // ----- Me and creator applications -----
  Future<CommunityMe> me() async => CommunityMe.fromJson(await _api.get('$_base/me/') as Map<String, dynamic>);

  Future<void> apply({required String story, required String motivation}) =>
      _api.post('$_base/applications/', {'story': story, 'motivation': motivation});

  // ----- Circles -----
  Future<Paged<Circle>> circles({String search = '', CircleTopic? topic, bool joined = false, int page = 1}) => _page(
        '$_base/',
        Circle.fromJson,
        query: {
          if (search.trim().isNotEmpty) 'search': search.trim(),
          if (topic != null) 'topic': topic.api,
          if (joined) 'joined': 'true',
        },
        page: page,
      );

  Future<Circle> circle(int id) async => Circle.fromJson(await _api.get('$_base/$id/') as Map<String, dynamic>);

  Future<Circle> createCircle({required String name, required String description, required CircleTopic topic}) async =>
      Circle.fromJson(await _api.post('$_base/', {'name': name, 'description': description, 'topic': topic.api}) as Map<String, dynamic>);

  Future<void> join(int id) => _api.post('$_base/$id/join/', const {});
  Future<void> leave(int id) => _api.post('$_base/$id/leave/', const {});
  Future<void> close(int id) => _api.post('$_base/$id/close/', const {});

  // ----- Posts and comments -----
  Future<Paged<Post>> feed({int page = 1}) => _page('$_base/feed/', Post.fromJson, page: page);
  Future<Paged<Post>> posts(int circleId, {int page = 1}) => _page('$_base/$circleId/posts/', Post.fromJson, page: page);
  Future<Post> post(int id) async => Post.fromJson(await _api.get('$_base/posts/$id/') as Map<String, dynamic>);

  Future<Post> createPost(int circleId, {required String body, required bool anonymous}) async =>
      Post.fromJson(await _api.post('$_base/$circleId/posts/', {'body': body, 'is_anonymous': anonymous}) as Map<String, dynamic>);

  Future<void> deletePost(int id) => _api.delete('$_base/posts/$id/');

  Future<Paged<Comment>> comments(int postId, {int page = 1}) => _page('$_base/posts/$postId/comments/', Comment.fromJson, page: page);

  Future<Comment> addComment(int postId, {required String body, required bool anonymous}) async =>
      Comment.fromJson(await _api.post('$_base/posts/$postId/comments/', {'body': body, 'is_anonymous': anonymous}) as Map<String, dynamic>);

  Future<void> deleteComment(int id) => _api.delete('$_base/comments/$id/');

  Future<void> react(int postId, Reaction r, bool on) =>
      on ? _api.put('$_base/posts/$postId/reactions/${r.api}/', const {}) : _api.delete('$_base/posts/$postId/reactions/${r.api}/');

  Future<void> hidePost(int id) => _api.post('$_base/posts/$id/hide/', const {});

  /// [target] is 'posts' or 'comments'.
  Future<void> blockAuthor(String target, int id) => _api.post('$_base/$target/$id/block-author/', const {});
  Future<void> removeAuthor(String target, int id) => _api.post('$_base/$target/$id/remove-author/', const {});

  Future<List<BlockedPerson>> blocks() async {
    final body = await _api.get('$_base/blocks/', query: {'page_size': '50'});
    final list = body is Map<String, dynamic> ? body['results'] as List? ?? const [] : body as List? ?? const [];
    return list.whereType<Map<String, dynamic>>().map(BlockedPerson.fromJson).toList();
  }

  Future<void> unblock(int id) => _api.delete('$_base/blocks/$id/');

  // ----- Activities -----
  Future<Paged<Activity>> activities(int circleId, {bool past = false, int page = 1}) =>
      _page('$_base/$circleId/activities/', Activity.fromJson, query: {'when': past ? 'past' : 'upcoming'}, page: page);

  Future<Activity> activity(int id) async => Activity.fromJson(await _api.get('$_base/activities/$id/') as Map<String, dynamic>);

  Future<Activity> organise(int circleId, Map<String, dynamic> body) async =>
      Activity.fromJson(await _api.post('$_base/$circleId/activities/', body) as Map<String, dynamic>);

  Future<Activity> signUp(int id) async => Activity.fromJson(await _api.post('$_base/activities/$id/signup/', const {}) as Map<String, dynamic>);
  Future<void> cancelSignUp(int id) => _api.delete('$_base/activities/$id/signup/');
  Future<void> cancelActivity(int id) => _api.post('$_base/activities/$id/cancel/', const {});

  Future<List<City>> cities(String search) async {
    final body = await _api.get('/reference/cities/', query: {'country': 'PK', if (search.isNotEmpty) 'search': search});
    return (body as List).whereType<Map<String, dynamic>>().map(City.fromJson).toList();
  }

  // ----- Reports -----
  /// Returns the safety notice for a self-harm report, otherwise null.
  Future<SafetyNotice?> report(ReportTarget target, int id, ReportReason reason, {String description = ''}) async {
    final body = await _api.post('$_base/reports/', {
      'target': target.name,
      'id': id,
      'reason': reason.api,
      if (description.trim().isNotEmpty) 'description': description.trim(),
    });
    final safety = body is Map<String, dynamic> ? body['safety'] : null;
    return safety is Map<String, dynamic> ? SafetyNotice.fromJson(safety) : null;
  }
}
