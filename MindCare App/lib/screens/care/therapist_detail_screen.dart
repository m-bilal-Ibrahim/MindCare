import 'package:flutter/material.dart';

import '../../core/services/api_client.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/app_feedback.dart';
import '../../main.dart';
import '../../widgets/care/therapist_card.dart';
import '../../widgets/common/async_view.dart';
import '../../widgets/common/primary_button.dart';
import '../messaging/messages_screen.dart';
import '../profile/personal_details_screen.dart';
import 'browse_therapists_screen.dart';
import 'past_sessions_screen.dart';
import 'schedule_screen.dart';

typedef _Data = ({Map<String, dynamic>? card, Map<String, dynamic>? current, Map<String, dynamic>? pending});

/// One psychologist. Without [psychologistId], the patient's current one.
class TherapistDetailScreen extends StatefulWidget {
  const TherapistDetailScreen({super.key, this.psychologistId});
  final int? psychologistId;

  @override
  State<TherapistDetailScreen> createState() => _TherapistDetailScreenState();
}

class _TherapistDetailScreenState extends State<TherapistDetailScreen> {
  int _version = 0;
  bool _busy = false;

  Future<_Data> _load() async {
    final api = ApiClient.instance;
    final current = (await api.get('/relationships/current/') as Map<String, dynamic>)['relationship'] as Map<String, dynamic>?;
    final pending = rowsOf(await api.get('/relationships/requests/')).where((r) => r['status'] == 'pending').firstOrNull;
    final id = widget.psychologistId;
    final card = id == null
        ? (current?['psychologist'] as Map<String, dynamic>?)
        : await api.get('/psychologists/directory/$id/') as Map<String, dynamic>;
    return (card: card, current: current, pending: pending);
  }

  Future<void> _do(Future<void> Function() call, String success) async {
    setState(() => _busy = true);
    await runAction(context, call, success: success);
    if (mounted) {
      setState(() {
        _busy = false;
        _version++;
      });
    }
  }

  Future<void> _request(int id) async {
    setState(() => _busy = true);
    try {
      await ApiClient.instance.post('/relationships/requests/', {'psychologist': id});
      if (mounted) showMessage(context, "Request sent. You'll get a notification when they answer.");
    } on ApiException catch (e) {
      if (!mounted) return;
      final text = e.fieldErrors.isEmpty ? e.message : e.fieldErrors.values.first;
      // The backend asks for a date of birth before the first request.
      final needsDetails = e.fieldErrors.containsKey('date_of_birth');
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(
        content: Text(text),
        action: needsDetails ? SnackBarAction(label: 'Add it', onPressed: () => _push(const PersonalDetailsScreen())) : null,
      ));
    }
    if (mounted) {
      setState(() {
        _busy = false;
        _version++;
      });
    }
  }

  Future<void> _end() async {
    final sure = await showDialog<bool>(
      context: context,
      builder: (dialog) => AlertDialog(
        title: const Text('End care?'),
        content: const Text('Your upcoming sessions will be cancelled and you will no longer be able to message this psychologist.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(dialog, false), child: const Text('Keep')),
          TextButton(onPressed: () => Navigator.pop(dialog, true), child: const Text('End care', style: TextStyle(color: AppColors.sos))),
        ],
      ),
    );
    if (sure == true && mounted) await _do(() => ApiClient.instance.post('/relationships/current/end/', {'confirm': true}), 'Care ended.');
  }

  void _push(Widget screen) => Navigator.of(context).push(MaterialPageRoute(builder: (_) => MobileFrame(child: screen)));

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.background,
      appBar: AppBar(backgroundColor: AppColors.background, title: const Text('Your care')),
      body: AsyncView<_Data>(
        key: ValueKey(_version),
        load: _load,
        builder: (context, data, _) {
          final card = data.card;
          if (card == null) {
            return Center(
              child: MessageView(
                text: 'No therapist yet. Once a psychologist accepts your request, their details, messages and sessions will appear here.',
                icon: Icons.person_search_outlined,
                actionLabel: 'Find a therapist',
                onAction: () => _push(const BrowseTherapistsScreen()),
              ),
            );
          }
          final id = card['id'] as int;
          final mine = (data.current?['psychologist'] as Map<String, dynamic>?)?['id'] == id;
          final pendingHere = (data.pending?['psychologist'] as Map<String, dynamic>?)?['id'] == id;
          return ListView(
            padding: const EdgeInsets.fromLTRB(24, 8, 24, 32),
            children: [
              Center(child: PsychologistAvatar(card: card, radius: 42)),
              const SizedBox(height: 12),
              Text(card.fullName, textAlign: TextAlign.center, style: AppTextStyles.heading(size: 22)),
              if (card['qualifications'] != null) Text('${card['qualifications']}', textAlign: TextAlign.center, style: AppTextStyles.body(size: 13)),
              if (card.feeLabel != null) Text(card.feeLabel!, textAlign: TextAlign.center, style: AppTextStyles.body(size: 13, weight: FontWeight.w700, color: AppColors.textDark)),
              const SizedBox(height: 20),
              if ((card['bio'] as String? ?? '').isNotEmpty) ...[
                Text('ABOUT', style: AppTextStyles.label()),
                const SizedBox(height: 8),
                Text('${card['bio']}', style: const TextStyle(fontSize: 14, color: AppColors.textDark, height: 1.5)),
                const SizedBox(height: 16),
              ],
              if (card.names('specializations').isNotEmpty) ...[
                Text('SPECIALTIES', style: AppTextStyles.label()),
                const SizedBox(height: 8),
                Text(card.names('specializations')),
                const SizedBox(height: 16),
              ],
              if (card.names('languages').isNotEmpty) ...[
                Text('LANGUAGES', style: AppTextStyles.label()),
                const SizedBox(height: 8),
                Text(card.names('languages')),
                const SizedBox(height: 16),
              ],
              const SizedBox(height: 8),
              if (mine) ...[
                PrimaryButton(label: 'Book a session', icon: null, onPressed: () => _push(const ScheduleScreen())),
                const SizedBox(height: 10),
                OutlinedButton.icon(onPressed: () => _push(const MessagesScreen()), icon: const Icon(Icons.chat_bubble_outline, size: 16), label: const Text('Message')),
                OutlinedButton.icon(onPressed: () => _push(const PastSessionsScreen()), icon: const Icon(Icons.history, size: 16), label: const Text('Past sessions')),
                TextButton(onPressed: _busy ? null : _end, child: const Text('End care', style: TextStyle(color: AppColors.sos))),
              ] else if (pendingHere) ...[
                const Text('Your request is waiting for an answer.', textAlign: TextAlign.center),
                TextButton(
                  onPressed: _busy ? null : () => _do(() => ApiClient.instance.post('/relationships/requests/${data.pending!['id']}/cancel/', const {}), 'Request cancelled.'),
                  child: const Text('Cancel request', style: TextStyle(color: AppColors.sos)),
                ),
              ] else if (data.current != null)
                const Text('You already have a psychologist. End care with them before requesting another.', textAlign: TextAlign.center)
              else if (data.pending != null)
                const Text('You have a request waiting. Cancel it before sending another.', textAlign: TextAlign.center)
              else if (card['is_accepting_patients'] != true)
                const Text('Not accepting new patients right now.', textAlign: TextAlign.center)
              else
                PrimaryButton(label: 'Send care request', icon: null, loading: _busy, onPressed: () => _request(id)),
            ],
          );
        },
      ),
    );
  }
}
