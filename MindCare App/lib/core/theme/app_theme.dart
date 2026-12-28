import 'package:animations/animations.dart';
import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

import 'app_colors.dart';

class AppTheme {
  AppTheme._();

  static ThemeData light() {
    return ThemeData(
      useMaterial3: true,
      // Every pushed screen fades through, scaling up softly, instead of the
      // platform's default slide.
      pageTransitionsTheme: PageTransitionsTheme(
        builders: {for (final p in TargetPlatform.values) p: const FadeThroughPageTransitionsBuilder(fillColor: AppColors.background)},
      ),
      scaffoldBackgroundColor: AppColors.background,
      // Hover, press and ripple on every list row, tile and button use the
      // theme orange instead of grey.
      hoverColor: AppColors.progressActive.withValues(alpha: 0.07),
      highlightColor: AppColors.progressActive.withValues(alpha: 0.06),
      splashColor: AppColors.progressActive.withValues(alpha: 0.12),
      splashFactory: InkSparkle.splashFactory,
      fontFamily: GoogleFonts.inter().fontFamily,
      colorScheme: ColorScheme.fromSeed(
        seedColor: AppColors.accent,
        primary: AppColors.primaryDark,
        secondary: AppColors.progressActive,
        error: AppColors.sos,
        surface: AppColors.background,
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: AppColors.inputBackground,
        contentPadding: const EdgeInsets.symmetric(horizontal: 18, vertical: 16),
        border: OutlineInputBorder(borderRadius: BorderRadius.circular(16), borderSide: BorderSide.none),
        enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(16), borderSide: BorderSide.none),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(16),
          borderSide: const BorderSide(color: AppColors.primaryDark, width: 1.5),
        ),
        errorBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(16),
          borderSide: const BorderSide(color: AppColors.sos, width: 1.2),
        ),
      ),
    );
  }
}
