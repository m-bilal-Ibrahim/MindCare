import 'package:flutter/material.dart';

class AppColors {
  AppColors._();

  // The palette: cream FFF4D2, amber FFC15C, orange EE7022, deep brown 5B1A03
  // (colorhunt.co/palette/fff4d2ffc15cee70225b1a03). Orange is too light for
  // small text, so text, icons and buttons use [progressActive], its darker shade.
  static const amber = Color(0xFFFFC15C);
  static const accent = Color(0xFFEE7022);
  static const accentWarm = Color(0xFFD0580F);
  static const accentDeep = Color(0xFF8F3208);

  static const background = Color(0xFFFFF4D2);
  static const cardBackground = Color(0xFFFFFCF3);
  static const inputBackground = Color(0xFFFFFFFF);

  static const textDark = Color(0xFF3D1203);
  static const textMuted = Color(0xFF7D5A45);
  static const textLabel = Color(0xFF86624A);

  static const primaryDark = Color(0xFF5B1A03);
  static const border = Color(0xFFF0DDB0);
  static const progressTrack = Color(0xFFF6E1AE);
  static const progressActive = Color(0xFFB84A0A);

  // A true red, so it never blends in with the orange.
  static const sos = Color(0xFFC81E1E);

  // Moods keep their own hues: the colour is how people tell them apart.
  static const moodCalm = Color(0xFF35B24A);
  static const moodContent = Color(0xFFF3A428);
  static const moodStressed = Color(0xFFE5382B);
  static const moodAnxious = Color(0xFFF01259);
  static const moodLow = Color(0xFF1E76E6);
  static const moodNumb = Color(0xFF6FC3EE);
  static const moodAngry = Color(0xFFE3241C);
  static const moodHopeful = Color(0xFF17BE8B);
  static const moodTired = Color(0xFF8A79EA);

  static const chipSelected = Color(0xFFB84A0A);
  static const chipUnselected = Color(0xFFFFE6B3);
  static const chipTextUnselected = Color(0xFF5B1A03);

  static const infoBoxBackground = Color(0xFFFFE8BE);
  static const infoBoxText = Color(0xFF6B2404);

  static const dailyBright = Color(0xFFF3A428);
  static const dailyOkay = Color(0xFF2FBE55);
  static const dailyWobbly = Color(0xFFE5382B);
  static const dailyHeavy = Color(0xFF1B2FE0);
  static const dailyLost = Color(0xFF63C3EE);

  static const amberSegment = Color(0xFFD98A1E);
  static const dialRing = Color(0xFFF0DDB0);

  static const insightSunBg = Color(0xFFFFE0A3);
  static const insightBoltBg = Color(0xFFFBD9CF);
  static const insightLeafBg = Color(0xFFFFE6B3);

  static const breathGradientStart = Color(0xFFEE7022);
  static const breathGradientEnd = Color(0xFFB84A0A);
  static const reflectGradientStart = Color(0xFFFFC15C);
  static const reflectGradientEnd = Color(0xFFEE7022);

  // Care plan task categories
  static const programBreath = Color(0xFFEE7022);
  static const programBody = Color(0xFFD98A1E);
  static const programThinking = Color(0xFF8F3208);
  static const programReflect = Color(0xFFE8955A);

  // Motivation screen (dark theme)
  static const motivationBgStart = Color(0xFF5B1A03);
  static const motivationBgEnd = Color(0xFF220900);
  static const audioCardStart = Color(0xFFB8560F);
  static const audioCardEnd = Color(0xFF3D1203);
}