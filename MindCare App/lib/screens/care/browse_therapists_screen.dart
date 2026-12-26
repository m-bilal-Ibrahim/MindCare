import 'package:flutter/material.dart';

import '../../core/services/api_client.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/app_feedback.dart';
import '../../main.dart';
import '../../widgets/care/therapist_card.dart';
import '../../widgets/common/async_view.dart';
import '../../widgets/common/sos_button.dart';
import 'therapist_detail_screen.dart';

/// The Care tab: your psychologist or pending request, then the directory.
class BrowseTherapistsScreen extends StatefulWidget {
  const BrowseTherapistsScreen({super.key});

  @override
  State<BrowseTherapistsScreen> createState() => _BrowseTherapistsScreenState();
}

class _BrowseTherapistsScreenState extends State<BrowseTherapistsScreen> {
  static const _chips = ['All', 'Anxiety', 'Depression', 'Couples', 'Trauma'];
  String _chip = _chips.first;
  String _search = '';
  int _version = 0;

  Future<({Map<String, dynamic>? current, Map<String, dynamic>? pending, List<Map<String, dynamic>> cards})> _load() async {
    final api = ApiClient.instance;
    final current = await api.get('/relationships/current/') as Map<String, dynamic>;
    final requests = rowsOf(await api.get('/relationships/requests/'));
    final cards = <Map<String, dynamic>>[];
    for (var page = 1; page <= 5; page++) {
      final body = await api.get('/psychologists/directory/', query: {'page': '$page', 'page_size': '50'}) as Map<String, dynamic>;
      cards.addAll(rowsOf(body));
      if (body['next'] == null) break;
    }
    return (
      current: current['relationship'] as Map<String, dynamic>?,
      pending: requests.where((r) => r['status'] == 'pending').firstOrNull,
      cards: cards,
    );
  }

  Future<void> _open([int? id]) async {
    await Navigator.of(context).push(MaterialPageRoute(builder: (_) => MobileFrame(child: TherapistDetailScreen(psychologistId: id))));
    if (mounted) setState(() => _version++);
  }

  bool _matches(Map<String, dynamic> c) {
    final specialties = c.names('specializations').toLowerCase();
    if (_chip != 'All' && !specialties.contains(_chip.toLowerCase())) return false;
    final q = _search.trim().toLowerCase();
    return q.isEmpty || '${c.fullName} $specialties ${c.names('languages')}'.toLowerCase().contains(q);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: Stack(
          children: [
            ListView(
              padding: const EdgeInsets.fromLTRB(24, 16, 24, 150),
              children: [
                Text('CARE', style: AppTextStyles.label()),
                const SizedBox(height: 6),
                Text('Find your person.', style: AppTextStyles.heading(size: 28)),
                const SizedBox(height: 18),
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 18),
                  decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(18)),
                  child: TextField(
                    onChanged: (v) => setState(() => _search = v),
                    decoration: const InputDecoration(
                      icon: Icon(Icons.search, color: AppColors.textMuted),
                      border: InputBorder.none,
                      hintText: 'Search by name, specialty, language...',
                      contentPadding: EdgeInsets.symmetric(vertical: 16),
                    ),
                  ),
                ),
                const SizedBox(height: 14),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    for (final chip in _chips)
                      ChoiceChip(
                        label: Text(chip),
                        selected: _chip == chip,
                        showCheckmark: false,
                        selectedColor: AppColors.chipSelected,
                        backgroundColor: AppColors.chipUnselected,
                        labelStyle: TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: _chip == chip ? Colors.white : AppColors.chipTextUnselected),
                        onSelected: (_) => setState(() => _chip = chip),
                      ),
                  ],
                ),
                const SizedBox(height: 18),
                AsyncView(
                  key: ValueKey(_version),
                  load: _load,
                  builder: (context, data, reload) {
                    final mine = (data.current ?? data.pending)?['psychologist'] as Map<String, dynamic>?;
                    final shown = data.cards.where(_matches).toList();
                    return Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        if (mine != null)
                          Card(
                            color: const Color(0xFFDCEAE2),
                            margin: const EdgeInsets.only(bottom: 16),
                            child: ListTile(
                              leading: PsychologistAvatar(card: mine, radius: 20),
                              title: Text(mine.fullName, style: const TextStyle(fontWeight: FontWeight.w700)),
                              subtitle: Text(data.current != null ? 'Your psychologist' : 'Request sent. Waiting for an answer.'),
                              trailing: const Icon(Icons.chevron_right),
                              onTap: () => _open(data.current != null ? null : mine['id'] as int),
                            ),
                          ),
                        if (data.cards.isEmpty)
                          const MessageView(text: 'No psychologists listed yet', icon: Icons.person_search_outlined)
                        else if (shown.isEmpty)
                          const MessageView(text: 'No therapists match this filter.', icon: Icons.search_off)
                        else
                          for (final c in shown) TherapistCard(card: c, onView: () => _open(c['id'] as int)),
                      ],
                    );
                  },
                ),
              ],
            ),
            const Positioned(right: 0, bottom: 90, child: SosButton()),
          ],
        ),
      ),
    );
  }
}
