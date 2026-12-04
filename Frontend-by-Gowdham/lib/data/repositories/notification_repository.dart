import '../../core/api/api_client.dart';
import '../mock_data/sample_notifications.dart';
import '../models/app_notification.dart';

/// The logged-in user's notifications. Without a backend ([api] null) it
/// returns sample notifications, and marking them read changes nothing
/// outside the page.
class NotificationRepository {
  const NotificationRepository(this.api);

  final ApiClient? api;

  Future<List<AppNotification>> list() async {
    final api = this.api;
    if (api == null) return SampleNotifications.all();
    final json = await api.get('/v1/notifications');
    return readJson(
      () => [
        for (final item in json['notifications'] as List)
          AppNotification.fromJson(item as Map<String, dynamic>),
      ],
    );
  }

  Future<void> markRead(String id) async {
    await api?.post('/v1/notifications/${Uri.encodeComponent(id)}/read');
  }

  Future<void> markAllRead() async {
    await api?.post('/v1/notifications/read-all');
  }
}
