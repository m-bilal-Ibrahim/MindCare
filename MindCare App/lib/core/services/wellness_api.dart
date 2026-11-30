import '../../models/wellness_data.dart';
import 'api_client.dart';

/// Wellness library endpoints (/wellness/).
class WellnessApi {
  WellnessApi([ApiClient? client]) : _api = client ?? ApiClient.instance;

  final ApiClient _api;

  static const pageSize = 20;

  Future<WellnessPage> items(WellnessFilters filters, {int page = 1}) =>
      _page('/wellness/items/', {...filters.toQuery(), 'page': '$page', 'page_size': '$pageSize'});

  Future<WellnessPage> favourites({int page = 1}) => _page('/wellness/favourites/', {'page': '$page', 'page_size': '$pageSize'});

  Future<WellnessDetail> item(int id) async => WellnessDetail.fromJson(await _api.get('/wellness/items/$id/') as Map<String, dynamic>);

  Future<void> setFavourite(int id, bool favourite) async {
    if (favourite) {
      await _api.put('/wellness/items/$id/favourite/', const {});
    } else {
      await _api.delete('/wellness/items/$id/favourite/');
    }
  }

  Future<WellnessPage> _page(String path, Map<String, String> query) async {
    final map = await _api.get(path, query: query) as Map<String, dynamic>;
    final results = (map['results'] as List? ?? const []).whereType<Map<String, dynamic>>().map(WellnessItem.fromJson).toList();
    return WellnessPage(items: results, hasMore: map['next'] != null, disclaimer: map['disclaimer'] as String?);
  }
}
