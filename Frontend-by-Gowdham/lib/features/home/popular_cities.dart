import '../../core/constants/app_assets.dart';
import '../../core/utils/formatters.dart';
import '../../data/models/hotel.dart';

/// A city on the homepage, with its hotels.
class PopularCity {
  const PopularCity(this.name, this.hotels);

  final String name;

  /// Never empty.
  final List<Hotel> hotels;

  /// Photos of the cities themselves, and what the slideshow says about them.
  static const _known = {
    'Bangalore': (
      photo: AppAssets.cityBangalore,
      title: 'Breathe Easy in Bangalore.',
      line: 'Grand landmarks, leafy parks and a café on every corner.',
    ),
    'Chennai': (
      photo: AppAssets.cityChennai,
      title: 'Meet the Sea in Chennai.',
      line: 'Marina Beach mornings, old temples and filter coffee.',
    ),
    'Coimbatore': (
      photo: AppAssets.cityCoimbatore,
      title: 'Find the Hills in Coimbatore.',
      line: 'Tea slopes and quiet lakes in the Western Ghats nearby.',
    ),
    'Goa': (
      photo: AppAssets.cityGoa,
      title: 'Slow Right Down in Goa.',
      line: 'Palm-lined beaches and long Arabian Sea sunsets.',
    ),
    'Hyderabad': (
      photo: AppAssets.cityHyderabad,
      title: 'Feel the Charm of Hyderabad.',
      line: 'Charminar, busy old bazaars and famous biryani.',
    ),
  };

  /// Cities without a photo of their own use their best hotel's.
  String get photo =>
      _known[name]?.photo ??
      hotels.reduce((a, b) => a.rating >= b.rating ? a : b).image;

  String get title => _known[name]?.title ?? 'Explore $name.';

  String get subtitle =>
      [?_known[name]?.line, '$stays from $lowestPrice a night.'].join(' ');

  /// 3 stays
  String get stays => Formatters.count(hotels.length, 'stay');

  String get lowestPrice => Formatters.inr(
    hotels.map((h) => h.pricePerNight).reduce((a, b) => a < b ? a : b),
  );

  int get _reviews => hotels.fold(0, (sum, h) => sum + h.reviewCount);

  /// The hotels' cities, most popular first: those with the most guest reviews.
  // shortcut: reviews count all time, not lately; rank by recent bookings from
  // the backend once there are real ones.
  static List<PopularCity> rank(List<Hotel> hotels) {
    final byCity = <String, List<Hotel>>{};
    for (final hotel in hotels) {
      byCity.putIfAbsent(hotel.city, () => []).add(hotel);
    }
    return [
      for (final MapEntry(:key, :value) in byCity.entries)
        PopularCity(key, value),
    ]..sort((a, b) => b._reviews.compareTo(a._reviews));
  }
}
