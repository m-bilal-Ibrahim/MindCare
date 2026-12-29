/// Features without a backend yet, hidden from the App. When the backend for
/// one is live, connect it and set it to true: its pages and links come back.
abstract final class Features {
  static const peerTalk = false;

  /// MindCare Premium and the outings that belong to it.
  static const premium = false;
  static const ratings = false;
  static const monthlyPlans = false;
}
