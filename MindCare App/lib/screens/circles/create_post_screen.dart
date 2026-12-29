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
import '../../widgets/common/skeleton.dart';
import '../../widgets/common/sos_button.dart';
import 'circle_detail_screen.dart' show SafetyNoticeBox;

/// Message rule from validation-rules.md (posts 1–2000, comments 1–1000).
String? messageError(String text, {required String label, required int max}) {
  final v = Validators.normalizeMultiline(text);
  if (v.isEmpty || v.length > max) return '$label must be between 1 and $max characters.';
  if (RegExp(r'<[A-Za-z/!?]').hasMatch(v)) return "$label can't contain HTML tags.";
  if (!RegExp(r'[\p{L}\p{N}]', unicode: true).hasMatch(v)) return '$label must contain at least one letter or number.';
  return null;
}

/// "Post anonymously", on by default. Turning it off only works with a
/// public profile; the backend's message says so when it refuses.
class AnonymousSwitch extends StatelessWidget {
  const AnonymousSwitch({super.key, required this.value, required this.onChanged, this.dense = false});
  final bool value;
  final ValueChanged<bool> onChanged;
  final bool dense;

  @override
  Widget build(BuildContext context) {
    return SwitchListTile(
      value: value,
      onChanged: onChanged,
      dense: dense,
      contentPadding: EdgeInsets.zero,
      activeThumbColor: Colors.white,
      activeTrackColor: AppColors.progressActive,
      title: Text('Post anonymously', style: AppTextStyles.body(size: dense ? 13 : 15, color: AppColors.textDark, weight: FontWeight.w600)),
      subtitle: dense
          ? null
          : Text(
              value ? 'Others see a nickname for you in this circle.' : 'Others see your real name. This needs a public profile.',
              style: AppTextStyles.body(size: 12),
            ),
    );
  }
}

class CreatePostScreen extends StatefulWidget {
  const CreatePostScreen({super.key, this.initialCircle});
  final Circle? initialCircle;

  @override
  State<CreatePostScreen> createState() => _CreatePostScreenState();
}

class _CreatePostScreenState extends State<CreatePostScreen> {
  final _controller = TextEditingController();
  Circle? _selected;
  bool _anonymous = true;
  bool _posting = false;
  String? _bodyError;
  String? _anonymousError;
  String? _error;

  @override
  void initState() {
    super.initState();
    _selected = widget.initialCircle;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      final p = context.read<CirclesProvider>();
      if (mounted && !p.mine.hasData) p.loadMine();
    });
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    final error = messageError(_controller.text, label: 'Post', max: 2000);
    if (_selected == null || error != null) return setState(() => _bodyError = error);
    final p = context.read<CirclesProvider>();
    setState(() {
      _posting = true;
      _bodyError = _anonymousError = _error = null;
    });
    try {
      await p.api.createPost(_selected!.id, body: Validators.normalizeMultiline(_controller.text), anonymous: _anonymous);
      p.loadFeed();
      if (mounted) Navigator.of(context).pop(true);
    } on ApiException catch (e) {
      if (mounted) {
        setState(() {
          _bodyError = e.fieldErrors['body'];
          _anonymousError = e.fieldErrors['is_anonymous'];
          _error = _bodyError == null && _anonymousError == null ? e.message : null;
        });
      }
    } finally {
      if (mounted) setState(() => _posting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final p = context.watch<CirclesProvider>();
    final circles = (p.mine.data ?? const <Circle>[]).where((c) => c.isOpen).toList();
    final length = Validators.normalizeMultiline(_controller.text).length;

    return Scaffold(
      backgroundColor: AppColors.background,
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 24),
          child: ListView(
            children: cascade([
              const SizedBox(height: 8),
              Row(
                children: [
                  IconButton(onPressed: () => Navigator.of(context).maybePop(), icon: const Icon(Icons.close, color: AppColors.textDark)),
                  const Expanded(
                    child: Text(
                      'NEW POST',
                      textAlign: TextAlign.center,
                      style: TextStyle(letterSpacing: 1, color: AppColors.textLabel, fontWeight: FontWeight.w600, fontSize: 12),
                    ),
                  ),
                  const SizedBox(width: 48),
                ],
              ),
              const SizedBox(height: 8),
              Text.rich(
                TextSpan(
                  style: AppTextStyles.heading(size: 28),
                  children: [
                    const TextSpan(text: 'Share with '),
                    TextSpan(text: 'your circle.', style: AppTextStyles.heading(size: 28, style: FontStyle.italic)),
                  ],
                ),
              ),
              const SizedBox(height: 8),
              Text(
                "You're anonymous by default. If your profile is public, you can choose to post under your real name.",
                style: AppTextStyles.body(),
              ),
              const SizedBox(height: 22),
              Text('POST TO', style: AppTextStyles.label()),
              const SizedBox(height: 10),
              if (p.mine.data == null && p.mine.error == null)
                const Shimmer(
                  child: Wrap(
                    spacing: 10,
                    runSpacing: 10,
                    children: [SkeletonBox(width: 120, height: 38, radius: 19), SkeletonBox(width: 96, height: 38, radius: 19), SkeletonBox(width: 140, height: 38, radius: 19)],
                  ),
                )
              else if (circles.isEmpty)
                Text('Join a circle first, then you can post in it.', style: AppTextStyles.body(size: 13))
              else
                Wrap(
                  spacing: 10,
                  runSpacing: 10,
                  children: circles.map((c) {
                    final selected = c.id == _selected?.id;
                    return GestureDetector(
                      onTap: () => setState(() => _selected = c),
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
                        decoration: BoxDecoration(
                          color: selected ? AppColors.chipSelected : AppColors.chipUnselected,
                          borderRadius: BorderRadius.circular(30),
                        ),
                        child: Text(
                          c.name,
                          style: TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: selected ? Colors.white : AppColors.chipTextUnselected),
                        ),
                      ),
                    );
                  }).toList(),
                ),
              if ((_selected?.psychologistsNotice ?? '').isNotEmpty) ...[
                const SizedBox(height: 14),
                SafetyNoticeBox(text: _selected!.psychologistsNotice),
              ],
              const SizedBox(height: 22),
              Text('YOUR POST', style: AppTextStyles.label()),
              const SizedBox(height: 10),
              Container(
                decoration: BoxDecoration(
                  color: Colors.white,
                  borderRadius: BorderRadius.circular(18),
                  border: Border.all(color: _bodyError != null ? AppColors.sos : Colors.transparent),
                ),
                child: TextField(
                  controller: _controller,
                  maxLines: 6,
                  maxLength: 2000,
                  onChanged: (_) => setState(() => _bodyError = null),
                  decoration: const InputDecoration(
                    border: InputBorder.none,
                    contentPadding: EdgeInsets.all(16),
                    hintText: "What's on your mind?",
                    counterText: '',
                  ),
                ),
              ),
              Padding(
                padding: const EdgeInsets.only(top: 6, left: 4),
                child: Row(
                  children: [
                    Expanded(child: Text(_bodyError ?? '', style: const TextStyle(color: AppColors.sos, fontSize: 12))),
                    Text('$length / 2000', style: AppTextStyles.body(size: 12, color: AppColors.textLabel)),
                  ],
                ),
              ),
              const SizedBox(height: 6),
              AnonymousSwitch(value: _anonymous, onChanged: (v) => setState(() => _anonymous = v)),
              if (_anonymousError != null) Text(_anonymousError!, style: const TextStyle(color: AppColors.sos, fontSize: 12)),
              const SizedBox(height: 10),
              Container(
                padding: const EdgeInsets.all(14),
                decoration: BoxDecoration(color: AppColors.infoBoxBackground, borderRadius: BorderRadius.circular(16)),
                child: const Row(
                  children: [
                    Icon(Icons.shield_outlined, size: 16, color: AppColors.infoBoxText),
                    SizedBox(width: 10),
                    Expanded(
                      child: Text(
                        'Your post appears straight away. Avoid sharing personal details like your phone number or address.',
                        style: TextStyle(fontSize: 12, color: AppColors.infoBoxText),
                      ),
                    ),
                  ],
                ),
              ),
              if (_error != null) ...[
                const SizedBox(height: 10),
                Text(_error!, style: const TextStyle(color: AppColors.sos, fontSize: 13)),
              ],
              const SizedBox(height: 24),
              Row(
                children: [
                  Expanded(
                    child: PrimaryButton(
                      label: _anonymous ? 'Post anonymously' : 'Post',
                      icon: null,
                      loading: _posting,
                      onPressed: _selected == null ? null : _submit,
                    ),
                  ),
                  const SizedBox(width: 12),
                  const SosButton(),
                ],
              ),
              const SizedBox(height: 24),
            ]),
          ),
        ),
      ),
    );
  }
}
