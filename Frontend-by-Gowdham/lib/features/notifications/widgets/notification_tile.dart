import 'package:material_ui/material_ui.dart';

import '../../../app/theme.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/utils/formatters.dart';
import '../../../data/models/app_notification.dart';

/// One notification. Unread ones have a dot and a bold title; tapping one
/// marks it read.
class NotificationTile extends StatelessWidget {
  const NotificationTile({
    super.key,
    required this.notification,
    required this.onTap,
  });

  final AppNotification notification;

  /// Null for read notifications.
  final VoidCallback? onTap;

  static IconData _icon(NotificationKind kind) => switch (kind) {
    NotificationKind.booking => Icons.hotel_outlined,
    NotificationKind.offer => Icons.local_offer_outlined,
    NotificationKind.account => Icons.person_outline_rounded,
    NotificationKind.general => Icons.notifications_none_rounded,
  };

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final unread = !notification.read;
    final muted = text.bodySmall?.copyWith(color: context.colors.textMuted);

    return Semantics(
      label: unread ? 'Unread' : null,
      child: Material(
        color: unread
            ? context.colors.surface
            : context.colors.surface.withAlpha(150),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(AppTheme.radiusLarge),
          side: BorderSide(
            color: unread ? context.colors.accentLight : context.colors.line,
          ),
        ),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: onTap,
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                CircleAvatar(
                  backgroundColor: context.colors.tint,
                  foregroundColor: context.colors.primary,
                  child: Icon(_icon(notification.kind)),
                ),
                const SizedBox(width: 14),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        notification.title,
                        style: text.titleSmall?.copyWith(
                          fontWeight: unread
                              ? FontWeight.w700
                              : FontWeight.w500,
                        ),
                      ),
                      if (notification.body.isNotEmpty) ...[
                        const SizedBox(height: 4),
                        Text(
                          notification.body,
                          style: text.bodyMedium?.copyWith(
                            color: context.colors.textMuted,
                          ),
                        ),
                      ],
                      const SizedBox(height: 6),
                      Text(
                        Formatters.relative(notification.createdAt),
                        style: muted,
                      ),
                    ],
                  ),
                ),
                if (unread)
                  Container(
                    width: 10,
                    height: 10,
                    margin: const EdgeInsets.only(left: 8, top: 6),
                    decoration: BoxDecoration(
                      color: context.colors.accent,
                      shape: BoxShape.circle,
                    ),
                  ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
