import 'dart:async';

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../widgets/motion/motion.dart';
import '../../core/services/api_client.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/date_labels.dart';
import '../../core/utils/validators.dart';
import '../../models/community_data.dart';
import '../../models/profile_data.dart' show City;
import '../../providers/circles_provider.dart';
import '../../widgets/common/primary_button.dart';
import '../../widgets/common/skeleton.dart';
import '../../widgets/profile/profile_widgets.dart';
import '../../widgets/wellness/wellness_widgets.dart' show WellnessPill;

const _timeMessage = 'Choose a time at least 1 hour from now and no more than 90 days ahead.';

/// Creators: plan a walk, coffee, meal or hike for one circle.
class OrganiseActivityScreen extends StatefulWidget {
  const OrganiseActivityScreen({super.key, required this.circle});
  final Circle circle;

  @override
  State<OrganiseActivityScreen> createState() => _OrganiseActivityScreenState();
}

class _OrganiseActivityScreenState extends State<OrganiseActivityScreen> {
  final _title = TextEditingController();
  final _description = TextEditingController();
  final _place = TextEditingController();
  final _citySearch = TextEditingController();
  ActivityType _type = ActivityType.walk;
  City? _city;
  List<City> _cityOptions = const [];
  bool _searchingCities = false;
  Timer? _debounce;
  DateTime? _startsAt;
  int _spots = 6;
  bool _saving = false;
  bool _tried = false;
  Map<String, String> _server = const {};
  String? _error;

  @override
  void dispose() {
    _debounce?.cancel();
    for (final c in [_title, _description, _place, _citySearch]) {
      c.dispose();
    }
    super.dispose();
  }

  String? _titleRule() {
    final error = Validators.freeText(_title.text, label: 'Title', min: 3, max: 80, optional: false);
    return error ?? (_title.text.contains('\n') ? 'Title must be a single line.' : null);
  }

  String? _descriptionRule() => Validators.freeText(_description.text, label: 'Description', min: 10, max: 1000, optional: false);
  String? _placeRule() => Validators.freeText(_place.text, label: 'Meeting place', min: 5, max: 200, optional: false);

  String? _timeRule() {
    if (_startsAt == null) return _timeMessage;
    final now = DateTime.now();
    if (_startsAt!.isBefore(now.add(const Duration(hours: 1))) || _startsAt!.isAfter(now.add(const Duration(days: 90)))) return _timeMessage;
    return null;
  }

  String? _err(String key, String? Function() rule) => _server[key] ?? (_tried ? rule() : null);

  void _searchCities(String q) {
    setState(() => _city = null);
    _debounce?.cancel();
    _debounce = Timer(const Duration(milliseconds: 350), () async {
      setState(() => _searchingCities = true);
      var list = const <City>[];
      try {
        list = await context.read<CirclesProvider>().api.cities(q.trim());
      } on ApiException catch (_) {
        // No options; the patient can type again.
      }
      if (!mounted || _citySearch.text != q) return; // an older search's answer
      setState(() {
        _searchingCities = false;
        _cityOptions = list.take(6).toList();
      });
    });
  }

  Future<void> _pickTime() async {
    final now = DateTime.now();
    final first = now.add(const Duration(hours: 1));
    final day = await showDatePicker(
      context: context,
      initialDate: _startsAt ?? first,
      firstDate: DateTime(first.year, first.month, first.day),
      lastDate: now.add(const Duration(days: 90)),
    );
    if (day == null || !mounted) return;
    final time = await showTimePicker(context: context, initialTime: TimeOfDay.fromDateTime(_startsAt ?? first.add(const Duration(minutes: 30))));
    if (time == null) return;
    setState(() {
      _startsAt = DateTime(day.year, day.month, day.day, time.hour, time.minute);
      _server = Map.of(_server)..remove('starts_at');
    });
  }

  Future<void> _save() async {
    setState(() => _tried = true);
    if ([_titleRule(), _descriptionRule(), _placeRule(), _timeRule()].any((e) => e != null) || _city == null) return;
    final p = context.read<CirclesProvider>();
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await p.api.organise(widget.circle.id, {
        'activity_type': _type.api,
        'title': Validators.normalizeLine(_title.text),
        'description': Validators.normalizeMultiline(_description.text),
        'meeting_place': Validators.normalizeMultiline(_place.text),
        'city': _city!.id,
        // With the offset, so the backend reads the patient's local time.
        'starts_at': _withOffset(_startsAt!),
        'spots': _spots,
      });
      if (mounted) Navigator.of(context).pop(true);
    } on ApiException catch (e) {
      if (mounted) {
        setState(() {
          _server = e.fieldErrors;
          _error = e.fieldErrors.isEmpty ? e.message : null;
        });
      }
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  static String _withOffset(DateTime t) {
    String two(int n) => n.abs().toString().padLeft(2, '0');
    final o = t.timeZoneOffset;
    final sign = o.isNegative ? '-' : '+';
    return '${t.year}-${two(t.month)}-${two(t.day)}T${two(t.hour)}:${two(t.minute)}:00$sign${two(o.inHours)}:${two(o.inMinutes % 60)}';
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(24, 8, 24, 32),
          children: cascade([
            const ProfileTopBar(label: 'ORGANISE AN ACTIVITY'),
            const SizedBox(height: 8),
            Text('Meet up, gently.', style: AppTextStyles.heading(size: 28)),
            const SizedBox(height: 6),
            Text('For ${widget.circle.name}. The meeting place is only shared with people who sign up.', style: AppTextStyles.body()),
            const SizedBox(height: 20),
            const FieldLabel('TYPE'),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [for (final t in ActivityType.values) WellnessPill(label: t.label, selected: _type == t, onTap: () => setState(() => _type = t))],
            ),
            const SizedBox(height: 18),
            const FieldLabel('TITLE'),
            TextField(
              controller: _title,
              maxLength: 80,
              onChanged: (_) => setState(() => _server = Map.of(_server)..remove('title')),
              decoration: profileInputDecoration('e.g. Saturday morning walk', error: _err('title', _titleRule)).copyWith(counterText: ''),
            ),
            const SizedBox(height: 14),
            const FieldLabel('DESCRIPTION'),
            TextField(
              controller: _description,
              minLines: 3,
              maxLines: 6,
              maxLength: 1000,
              onChanged: (_) => setState(() => _server = Map.of(_server)..remove('description')),
              decoration: profileInputDecoration('What to expect', error: _err('description', _descriptionRule)),
            ),
            const SizedBox(height: 8),
            const FieldLabel('CITY'),
            TextField(
              controller: _citySearch,
              onChanged: _searchCities,
              decoration: profileInputDecoration(
                'Start typing a city',
                error: _server['city'] ?? (_tried && _city == null ? 'Choose a city from the list.' : null),
              ),
            ),
            if (_city == null && _searchingCities && _cityOptions.isEmpty)
              const Padding(
                padding: EdgeInsets.fromLTRB(16, 14, 16, 4),
                child: Shimmer(child: SkeletonLines(lines: 3, gap: 14)),
              ),
            if (_city == null)
              for (final c in _cityOptions)
                ListTile(
                  dense: true,
                  title: Text(c.name),
                  onTap: () => setState(() {
                    _city = c;
                    _citySearch.text = c.name;
                    _cityOptions = const [];
                    _searchingCities = false;
                    _server = Map.of(_server)..remove('city');
                  }),
                ),
            const SizedBox(height: 14),
            const FieldLabel('MEETING PLACE'),
            TextField(
              controller: _place,
              maxLength: 200,
              onChanged: (_) => setState(() => _server = Map.of(_server)..remove('meeting_place')),
              decoration: profileInputDecoration('e.g. Gate 2 of the park, by the benches', error: _err('meeting_place', _placeRule)),
            ),
            const SizedBox(height: 8),
            const FieldLabel('WHEN'),
            PickerField(
              text: _startsAt == null ? 'Choose a date and time' : '${DateLabels.long(_startsAt!)}, ${DateLabels.time(_startsAt!)}',
              placeholder: _startsAt == null,
              icon: Icons.event_outlined,
              onTap: _pickTime,
              error: _err('starts_at', _timeRule),
            ),
            const SizedBox(height: 18),
            const FieldLabel('SPOTS'),
            Row(
              children: [
                IconButton(
                  tooltip: 'Fewer spots',
                  onPressed: _spots > 2 ? () => setState(() => _spots--) : null,
                  icon: const Icon(Icons.remove_circle_outline),
                ),
                Text('$_spots', style: AppTextStyles.heading(size: 22)),
                IconButton(
                  tooltip: 'More spots',
                  onPressed: _spots < 50 ? () => setState(() => _spots++) : null,
                  icon: const Icon(Icons.add_circle_outline),
                ),
                Text('people (2–50)', style: AppTextStyles.body(size: 13)),
              ],
            ),
            if (_server['spots'] != null) FieldError(_server['spots']!),
            if (_error != null) ...[
              const SizedBox(height: 10),
              Text(_error!, style: const TextStyle(color: AppColors.sos, fontSize: 13)),
            ],
            const SizedBox(height: 24),
            PrimaryButton(label: 'Organise', icon: Icons.check, loading: _saving, onPressed: _save),
          ]),
        ),
      ),
    );
  }
}
