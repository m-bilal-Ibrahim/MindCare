class Hospital {
  const Hospital({
    required this.name,
    required this.address,
    required this.phoneNumber,
    this.openingHours = '',
    this.mapUrl,
  });

  final String name;
  final String address;
  final String phoneNumber;
  final String openingHours;

  /// Null when the hospital has no coordinates.
  final Uri? mapUrl;
}
