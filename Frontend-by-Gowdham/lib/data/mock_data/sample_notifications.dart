import '../models/app_notification.dart';

/// Fictional notifications for previewing the Notifications page.
abstract final class SampleNotifications {
  static List<AppNotification> all() {
    final now = DateTime.now();
    return [
      AppNotification(
        id: 'n-1',
        kind: NotificationKind.booking,
        title: 'Your Goa trip is confirmed',
        body: 'Palmera Cliff Resort, booking TV-48213. Check-in from 2 pm.',
        createdAt: now.subtract(const Duration(minutes: 25)),
      ),
      AppNotification(
        id: 'n-2',
        kind: NotificationKind.offer,
        title: 'Early bird stays: 20% off',
        body: 'Book at least 30 days before check-in with code EARLY20.',
        createdAt: now.subtract(const Duration(hours: 5)),
      ),
      AppNotification(
        id: 'n-3',
        kind: NotificationKind.account,
        title: 'Welcome to Travel Verse',
        body: 'Save hotels to your wishlist to compare them later.',
        createdAt: now.subtract(const Duration(days: 3)),
        read: true,
      ),
      AppNotification(
        id: 'n-4',
        kind: NotificationKind.booking,
        title: 'How was Coral House?',
        body: 'Tell other travellers about your stay in Chennai.',
        createdAt: now.subtract(const Duration(days: 42)),
        read: true,
      ),
    ];
  }
}
