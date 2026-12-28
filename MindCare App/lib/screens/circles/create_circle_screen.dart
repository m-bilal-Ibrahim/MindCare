import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../widgets/motion/motion.dart';
import '../../core/services/api_client.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/validators.dart';
import '../../models/community_data.dart';
import '../../providers/circles_provider.dart';
import '../../widgets/common/primary_button.dart';
import '../../widgets/profile/profile_widgets.dart';
import '../../widgets/wellness/wellness_widgets.dart' show WellnessPill;

/// "Organisation name" rule, 3–60 characters, for a circle's name.
String? circleNameError(String text) {
  final v = Validators.normalizeLine(text);
  if (!RegExp(r"^[\p{L}\p{N} &,.'’\-()/]*$", unicode: true).hasMatch(v)) {
    return "Community name can only contain letters, numbers, spaces and & , . ' - ( ) /";
  }
  if (v.length < 3 || v.length > 60) return 'Community name must be between 3 and 60 characters.';
  if (RegExp(r'\p{L}', unicode: true).allMatches(v).length < 2) return 'Community name must contain at least 2 letters.';
  return null;
}

/// Approved creators: name, description and topic.
class CreateCircleScreen extends StatefulWidget {
  const CreateCircleScreen({super.key});

  @override
  State<CreateCircleScreen> createState() => _CreateCircleScreenState();
}

class _CreateCircleScreenState extends State<CreateCircleScreen> {
  final _name = TextEditingController();
  final _description = TextEditingController();
  CircleTopic? _topic;
  bool _saving = false;
  final Set<String> _touched = {};
  Map<String, String> _server = const {};
  String? _error;

  String? get _nameError => _server['name'] ?? (_touched.contains('name') ? circleNameError(_name.text) : null);
  String? get _descriptionError =>
      _server['description'] ?? (_touched.contains('description') ? Validators.freeText(_description.text, label: 'Description', min: 10, max: 1000, optional: false) : null);

  bool get _valid =>
      _topic != null && circleNameError(_name.text) == null && Validators.freeText(_description.text, label: 'Description', min: 10, max: 1000, optional: false) == null;

  @override
  void dispose() {
    _name.dispose();
    _description.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    setState(() => _touched.addAll({'name', 'description'}));
    if (!_valid) return;
    final p = context.read<CirclesProvider>();
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await p.api.createCircle(name: Validators.normalizeLine(_name.text), description: Validators.normalizeMultiline(_description.text), topic: _topic!);
      if (mounted) Navigator.of(context).pop(true);
    } on ApiException catch (e) {
      if (mounted) {
        setState(() {
          _server = e.fieldErrors;
          _error = e.fieldErrors.containsKey('name') || e.fieldErrors.containsKey('description') ? null : e.message;
        });
      }
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final me = context.watch<CirclesProvider>().me.data;
    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(24, 8, 24, 32),
          children: cascade([
            const ProfileTopBar(label: 'NEW CIRCLE'),
            const SizedBox(height: 8),
            Text('Start a circle.', style: AppTextStyles.heading(size: 28)),
            const SizedBox(height: 6),
            Text(
              'Your real name is shown as its creator.'
              '${me == null ? '' : ' You run ${me.openCommunities} of ${me.maxOpenCommunities} open circles.'}',
              style: AppTextStyles.body(),
            ),
            const SizedBox(height: 20),
            const FieldLabel('NAME'),
            TextField(
              controller: _name,
              maxLength: 60,
              onChanged: (_) => setState(() {
                _touched.add('name');
                _server = Map.of(_server)..remove('name');
              }),
              decoration: profileInputDecoration('e.g. Calm Mornings', error: _nameError).copyWith(counterText: ''),
            ),
            const SizedBox(height: 18),
            const FieldLabel('WHAT IS IT FOR?'),
            TextField(
              controller: _description,
              minLines: 3,
              maxLines: 6,
              maxLength: 1000,
              onChanged: (_) => setState(() {
                _touched.add('description');
                _server = Map.of(_server)..remove('description');
              }),
              decoration: profileInputDecoration('A few lines about who it is for', error: _descriptionError),
            ),
            const SizedBox(height: 12),
            const FieldLabel('TOPIC'),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [for (final t in CircleTopic.values) WellnessPill(label: t.label, selected: _topic == t, onTap: () => setState(() => _topic = t))],
            ),
            if (_error != null) ...[
              const SizedBox(height: 12),
              Text(_error!, style: const TextStyle(color: AppColors.sos, fontSize: 13)),
            ],
            const SizedBox(height: 24),
            PrimaryButton(label: 'Create circle', icon: Icons.check, loading: _saving, onPressed: _topic == null ? null : _save),
          ]),
        ),
      ),
    );
  }
}
