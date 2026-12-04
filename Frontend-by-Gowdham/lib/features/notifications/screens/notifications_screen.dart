import 'package:material_ui/material_ui.dart';

import '../../../app/routes.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/utils/responsive.dart';
import '../../../core/widgets/app_page_scaffold.dart';
import '../../../core/widgets/sample_data_notice.dart';
import '../../../core/widgets/status_message.dart';
import '../../../data/models/app_notification.dart';
import '../widgets/notification_tile.dart';

/// The user's notifications, newest first, with "Mark all as read".
class NotificationsScreen extends StatefulWidget {
  const NotificationsScreen({
    super.key,
    required this.onLoad,
    required this.onMarkRead,
    required this.onMarkAllRead,
    required this.onLogIn,
    required this.navigation,
    this.needsLogin = false,
    this.sampleData = false,
  });

  /// Gets the notifications. Throw to show an error.
  final Future<List<AppNotification>> Function() onLoad;
  final Future<void> Function(String id) onMarkRead;
  final Future<void> Function() onMarkAllRead;
  final VoidCallback onLogIn;
  final AppNavigation navigation;

  /// Shows a login prompt instead of loading.
  final bool needsLogin;

  /// Adds the "sample data" notice, when there is no backend.
  final bool sampleData;

  @override
  State<NotificationsScreen> createState() => _NotificationsScreenState();
}

class _NotificationsScreenState extends State<NotificationsScreen> {
  List<AppNotification>? _items;
  Object? _error;

  bool get _hasUnread => _items?.any((item) => !item.read) ?? false;

  @override
  void initState() {
    super.initState();
    if (!widget.needsLogin) _load();
  }

  Future<void> _load() async {
    setState(() => _error = null);
    try {
      final items = await widget.onLoad();
      items.sort((a, b) => b.createdAt.compareTo(a.createdAt));
      if (mounted) setState(() => _items = items);
    } catch (error) {
      if (!mounted) return;
      setState(() => _error = error);
      if (_items != null) _tell("Couldn't refresh your notifications.");
    }
  }

  Future<void> _retry() async {
    setState(() => _items = null);
    await _load();
  }

  void _tell(String message) => ScaffoldMessenger.of(context)
    ..hideCurrentSnackBar()
    ..showSnackBar(SnackBar(content: Text(message)));

  /// Shows [ids] as read at once, and as unread again if the backend refuses.
  Future<void> _markRead(Set<String> ids, Future<void> Function() send) async {
    final before = _items;
    if (before == null) return;
    setState(() {
      _items = [
        for (final item in before)
          ids.contains(item.id) ? item.markedRead() : item,
      ];
    });
    try {
      await send();
    } catch (_) {
      if (!mounted) return;
      setState(() => _items = before);
      _tell("Couldn't mark as read. Try again.");
    }
  }

  void _markAllRead() => _markRead({
    for (final item in _items ?? const <AppNotification>[]) item.id,
  }, widget.onMarkAllRead);

  @override
  Widget build(BuildContext context) {
    final items = _items;
    final List<Widget> content;
    if (widget.needsLogin) {
      content = [
        StatusMessage.loginNeeded(
          title: 'Log in to see your notifications',
          body: 'Booking updates and offers for you appear here.',
          onLogIn: widget.onLogIn,
        ),
      ];
    } else if (_error case final error? when items == null) {
      content = [
        StatusMessage.loadFailed('your notifications', error, onRetry: _retry),
      ];
    } else if (items == null) {
      content = [
        const Padding(
          padding: EdgeInsets.all(48),
          child: Center(
            child: CircularProgressIndicator(
              semanticsLabel: 'Loading notifications',
            ),
          ),
        ),
      ];
    } else if (items.isEmpty) {
      content = [
        const StatusMessage(
          icon: Icons.notifications_none_rounded,
          title: 'No notifications yet',
          body: "We'll let you know here about your bookings and offers.",
        ),
      ];
    } else {
      content = [
        Column(
          spacing: 12,
          children: [
            for (final item in items)
              NotificationTile(
                key: ValueKey(item.id),
                notification: item,
                onTap: item.read
                    ? null
                    : () => _markRead({
                        item.id,
                      }, () => widget.onMarkRead(item.id)),
              ),
          ],
        ),
      ];
    }

    return AppPageScaffold(
      title: 'Notifications',
      route: AppRoutes.notifications,
      navigation: widget.navigation,
      actions: [
        if (_hasUnread)
          context.isMobile
              ? IconButton(
                  tooltip: 'Mark all as read',
                  onPressed: _markAllRead,
                  icon: const Icon(Icons.done_all_rounded),
                )
              : TextButton(
                  onPressed: _markAllRead,
                  style: TextButton.styleFrom(
                    foregroundColor: context.colors.primary,
                  ),
                  child: const Text('Mark all as read'),
                ),
      ],
      body: PageColumn(
        onRefresh: widget.needsLogin ? null : _load,
        children: [
          if (widget.sampleData && !widget.needsLogin) ...[
            const Align(
              alignment: AlignmentDirectional.centerStart,
              child: SampleDataNotice(
                message: "Sample notifications: the backend isn't connected.",
              ),
            ),
            const SizedBox(height: 16),
          ],
          ...content,
        ],
      ),
    );
  }
}
