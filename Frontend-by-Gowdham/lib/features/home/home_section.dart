/// Homepage destinations reachable from the navigation bar, in page order.
enum HomeSection {
  home('Home'),

  /// The preferred location field in the hero's search panel.
  location('Location Preferences'),
  explore('Explore'),
  threeD('3D Experiences'),
  assistant('AI Assistant');

  const HomeSection(this.label);
  final String label;

  /// Order in which items appear in the navigation bar.
  static const navigationOrder = [home, explore, location, threeD, assistant];
}
