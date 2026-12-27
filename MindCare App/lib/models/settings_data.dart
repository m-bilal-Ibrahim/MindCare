class WearableDevice {
  const WearableDevice({
    required this.name,
    required this.model,
    required this.batteryPercent,
    required this.lastSynced,
    required this.connected,
  });

  final String name;
  final String model;
  final int batteryPercent;
  final String lastSynced;
  final bool connected;
}