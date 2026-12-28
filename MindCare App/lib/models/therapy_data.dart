import 'package:flutter/material.dart';

/// The patient's next booked session, as supplied by the backend.
class UpcomingSession {
  const UpcomingSession({required this.startsAt, required this.therapistName, required this.mode});
  final DateTime startsAt;
  final String therapistName;
  final String mode; // e.g. 'Online'
}

/// A psychologist from the directory. The backend has no ratings or trials.
class Therapist {
  const Therapist({
    required this.id,
    required this.name,
    this.specialty = '',
    this.languages = '',
    this.yearsExperience,
    this.fee,
    this.sessionMinutes,
    this.accepting = false,
    this.bio = '',
    this.qualifications = '',
    this.photoUrl,
  });

  factory Therapist.fromJson(Map<String, dynamic> j) {
    String names(String key) => (j[key] as List? ?? const []).whereType<Map<String, dynamic>>().map((e) => e['name']).join(', ');
    return Therapist(
      id: j['id'] as int,
      name: j['full_name'] as String? ?? '',
      specialty: names('specializations'),
      languages: names('languages'),
      yearsExperience: j['years_of_experience'] as int?,
      fee: (j['session_fee_pkr'] as num?)?.toInt(),
      sessionMinutes: j['session_minutes'] as int?,
      accepting: j['is_accepting_patients'] == true,
      bio: j['bio'] as String? ?? '',
      qualifications: '${j['qualifications'] ?? ''}',
      photoUrl: j['photo_url'] as String?,
    );
  }

  final int id;
  final String name;
  final String specialty;
  final String languages;
  final int? yearsExperience;
  final int? fee;
  final int? sessionMinutes;
  final bool accepting;
  final String bio;
  final String qualifications;
  final String? photoUrl;

  String get initials {
    final parts = name.replaceFirst('Dr. ', '').trim().split(RegExp(r'\s+')).where((p) => p.isNotEmpty);
    return parts.take(2).map((p) => p[0].toUpperCase()).join();
  }

  Color get avatarColor => const Color(0xFFB84A0A);

  String get feeText => fee == null ? 'Fee not set' : 'Rs $fee';
}

class ScheduleSlot {
  const ScheduleSlot(this.time, this.status, {this.iso = ''});
  final String time;
  final String status; // 'free', 'booked', 'off'
  final String iso;
}

/// One day in the booking strip.
class WeekDay {
  const WeekDay(this.day);
  final DateTime day;

  static const _labels = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

  String get label => _labels[day.weekday - 1];
  int get date => day.day;
}
