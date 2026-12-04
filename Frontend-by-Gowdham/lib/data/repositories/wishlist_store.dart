import 'package:material_ui/material_ui.dart';

import '../../core/api/api_client.dart';
import '../../core/api/api_exception.dart';
import '../../core/auth/auth_session.dart';
import '../models/hotel.dart';

/// The hotels the user saved, shared by every page that shows a heart.
///
/// With a backend it belongs to the logged-in user: it loads on login and
/// empties on logout. Without one ([api] null) it lives in memory until the
/// app closes.
class WishlistStore extends ChangeNotifier {
  WishlistStore(this.api, this.session) {
    if (api == null) _hotels = [];
    session.addListener(_onSessionChanged);
  }

  final ApiClient? api;
  final AuthSession session;

  List<Hotel>? _hotels;
  Object? _error;
  String? _loadedFor;

  /// Null while loading, or while nobody is logged in.
  List<Hotel>? get hotels => _hotels;

  /// Why the last load failed, if it did.
  Object? get error => _error;
  bool contains(String hotelId) =>
      _hotels?.any((hotel) => hotel.id == hotelId) ?? false;
  Set<String> get ids => {...?_hotels?.map((hotel) => hotel.id)};

  /// False when the backend is connected and nobody is logged in.
  bool get canSave => api == null || session.isLoggedIn;

  void _onSessionChanged() {
    if (api == null) return;
    final userId = session.user?.id;
    if (userId == _loadedFor) return;
    _loadedFor = userId;
    _hotels = null;
    _error = null;
    notifyListeners();
    if (userId != null) load();
  }

  Future<void> load() async {
    final api = this.api;
    if (api == null || !session.isLoggedIn) return;
    final userId = session.user?.id;
    _error = null;
    _hotels = null;
    notifyListeners();
    try {
      final json = await api.get('/v1/wishlist');
      final hotels = readJson(
        () => [
          for (final hotel in json['hotels'] as List)
            Hotel.fromJson(hotel as Map<String, dynamic>),
        ],
      );
      if (session.user?.id != userId) return;
      _hotels = hotels;
    } catch (error) {
      if (session.user?.id != userId) return;
      _error = error;
    }
    notifyListeners();
  }

  /// Shows the change at once and undoes it if the backend refuses.
  Future<void> add(Hotel hotel) => _change(
    hotel,
    apply: (list) => list.insert(0, hotel),
    send: (api, path) => api.put(path),
  );

  Future<void> remove(Hotel hotel) => _change(
    hotel,
    apply: (list) => list.removeWhere((saved) => saved.id == hotel.id),
    send: (api, path) => api.delete(path),
  );

  Future<void> _change(
    Hotel hotel, {
    required void Function(List<Hotel> list) apply,
    required Future<void> Function(ApiClient api, String path) send,
  }) async {
    if (!canSave) throw const ApiException(ApiException.loginRequired);
    final before = _hotels;
    // Not loaded yet (or failed): the change waits for the backend.
    final after = [...?before];
    apply(after);
    _hotels = after;
    notifyListeners();
    final api = this.api;
    if (api == null) return;
    try {
      await send(api, '/v1/wishlist/${Uri.encodeComponent(hotel.id)}');
    } catch (_) {
      if (identical(_hotels, after)) {
        _hotels = before;
        notifyListeners();
      }
      rethrow;
    }
  }

  @override
  void dispose() {
    session.removeListener(_onSessionChanged);
    super.dispose();
  }
}
