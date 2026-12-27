import 'package:flutter/widgets.dart';
import 'package:provider/provider.dart';

import '../providers/aida_chat_provider.dart';
import '../providers/care_plan_provider.dart';
import '../providers/checkin_provider.dart';
import '../providers/circles_provider.dart';
import '../providers/motivation_provider.dart';
import '../providers/notifications_provider.dart';
import '../providers/onboarding_provider.dart';
import '../providers/profile_provider.dart';
import '../providers/user_session_provider.dart';
import '../providers/wellness_provider.dart';

/// Forgets everything about the signed-in patient, so the next person on this
/// phone never sees it, then signs out.
Future<void> endSession(BuildContext context) {
  context.read<MotivationProvider>().reset();
  context.read<WellnessProvider>().reset();
  context.read<ProfileProvider>().reset();
  context.read<CirclesProvider>().reset();
  context.read<NotificationsProvider>().reset();
  context.read<AidaChatProvider>().reset();
  context.read<CarePlanProvider>().reset();
  context.read<CheckinProvider>().reset();
  context.read<OnboardingProvider>().reset();
  return context.read<UserSessionProvider>().signOut();
}
