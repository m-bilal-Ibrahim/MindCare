import 'package:flutter/material.dart';

import '../../core/services/api_client.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/app_feedback.dart';
import '../../core/utils/validators.dart';
import '../../widgets/common/async_view.dart';
import '../../widgets/common/page_skeletons.dart';
import '../../widgets/common/primary_button.dart';

/// Up to three people SOS emails (/emergency/contacts/).
class EmergencyContactsScreen extends StatefulWidget {
  const EmergencyContactsScreen({super.key});

  @override
  State<EmergencyContactsScreen> createState() => _EmergencyContactsScreenState();
}

class _EmergencyContactsScreenState extends State<EmergencyContactsScreen> {
  int _version = 0;

  void _changed() => setState(() => _version++);

  Future<void> _delete(int id) async {
    if (await runAction(context, () => ApiClient.instance.delete('/emergency/contacts/$id/'), success: 'Contact removed.')) _changed();
  }

  Future<void> _add() async {
    final added = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      backgroundColor: AppColors.background,
      builder: (_) => const _ContactForm(),
    );
    if (added == true) _changed();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.background,
      appBar: AppBar(title: const Text('Emergency contacts'), backgroundColor: AppColors.background),
      body: AsyncView<List<Map<String, dynamic>>>(
      skeleton: const ListSkeleton(count: 3, leading: 0),
        key: ValueKey(_version),
        load: () async => rowsOf(await ApiClient.instance.get('/emergency/contacts/')),
        builder: (context, contacts, _) => ListView(
          padding: const EdgeInsets.all(20),
          children: [
            Text('When you send an SOS alert, these people get an email. You can add up to 3.', style: AppTextStyles.body()),
            const SizedBox(height: 16),
            if (contacts.isEmpty) const MessageView(text: 'No emergency contacts yet.', icon: Icons.group_add_outlined),
            for (final c in contacts)
              Card(
                color: Colors.white,
                child: ListTile(
                  title: Text('${c['name']}'),
                  subtitle: Text([c['relationship'], c['email'], c['phone']].where((v) => v != null && '$v'.isNotEmpty).join(' · ')),
                  trailing: IconButton(icon: const Icon(Icons.delete_outline), tooltip: 'Remove', onPressed: () => _delete(c['id'] as int)),
                ),
              ),
            const SizedBox(height: 16),
            if (contacts.length < 3) PrimaryButton(label: 'Add a contact', icon: null, onPressed: _add),
          ],
        ),
      ),
    );
  }
}

class _ContactForm extends StatefulWidget {
  const _ContactForm();

  @override
  State<_ContactForm> createState() => _ContactFormState();
}

class _ContactFormState extends State<_ContactForm> {
  static const _relationships = {
    'parent': 'Parent',
    'sibling': 'Sibling',
    'spouse_partner': 'Spouse or partner',
    'child': 'Child',
    'relative': 'Relative',
    'friend': 'Friend',
    'other': 'Other',
  };

  final _name = TextEditingController();
  final _email = TextEditingController();
  final _phone = TextEditingController();
  String _relationship = 'friend';
  bool _consent = false;
  bool _saving = false;
  Map<String, String> _errors = const {};

  @override
  void dispose() {
    _name.dispose();
    _email.dispose();
    _phone.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    final errors = <String, String>{
      if (_name.text.trim().isEmpty) 'name': 'Enter their name.' else 'name': ?Validators.personName(_name.text, label: 'Name'),
      'email': ?Validators.email(_email.text),
      'phone': ?Validators.phoneNumber(_phone.text),
      if (!_consent) 'consent_confirmed': 'Confirm that they agreed.',
    };
    setState(() => _errors = errors);
    if (errors.isNotEmpty) return;
    setState(() => _saving = true);
    try {
      await ApiClient.instance.post('/emergency/contacts/', {
        'name': _name.text.trim(),
        'relationship': _relationship,
        'email': _email.text.trim(),
        if (_phone.text.trim().isNotEmpty) 'phone': _phone.text.trim(),
        'consent_confirmed': true,
      });
      if (mounted) Navigator.of(context).pop(true);
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _saving = false;
        _errors = e.fieldErrors.isEmpty ? {'form': e.message} : e.fieldErrors;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: EdgeInsets.fromLTRB(20, 20, 20, 20 + MediaQuery.of(context).viewInsets.bottom),
      child: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text('Add a contact', style: AppTextStyles.heading(size: 20)),
            const SizedBox(height: 12),
            TextField(controller: _name, decoration: InputDecoration(hintText: 'Name', errorText: _errors['name'], errorMaxLines: 3)),
            const SizedBox(height: 10),
            DropdownButtonFormField<String>(
              initialValue: _relationship,
              items: [for (final r in _relationships.entries) DropdownMenuItem(value: r.key, child: Text(r.value))],
              onChanged: (v) => _relationship = v ?? _relationship,
            ),
            const SizedBox(height: 10),
            TextField(controller: _email, keyboardType: TextInputType.emailAddress, decoration: InputDecoration(hintText: 'Email', errorText: _errors['email'], errorMaxLines: 3)),
            const SizedBox(height: 10),
            TextField(controller: _phone, keyboardType: TextInputType.phone, decoration: InputDecoration(hintText: 'Phone (optional)', errorText: _errors['phone'], errorMaxLines: 3)),
            CheckboxListTile(
              contentPadding: EdgeInsets.zero,
              value: _consent,
              onChanged: (v) => setState(() => _consent = v ?? false),
              controlAffinity: ListTileControlAffinity.leading,
              title: const Text('This person agreed to be my emergency contact'),
              subtitle: _errors['consent_confirmed'] == null ? null : Text(_errors['consent_confirmed']!, style: const TextStyle(color: AppColors.sos)),
            ),
            if (_errors['form'] != null || _errors['relationship'] != null)
              Text(_errors['form'] ?? _errors['relationship']!, style: const TextStyle(color: AppColors.sos)),
            const SizedBox(height: 8),
            PrimaryButton(label: 'Save contact', icon: null, loading: _saving, onPressed: _save),
          ],
        ),
      ),
    );
  }
}
