import 'package:material_ui/material_ui.dart';

import '../../../app/theme.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/utils/responsive.dart';
import '../../../core/widgets/app_image.dart';
import '../../../core/widgets/custom_button.dart';
import '../../../data/models/booking.dart';

/// One booking: photo, status, hotel, dates, guests and total.
class BookingCard extends StatelessWidget {
  const BookingCard({
    super.key,
    required this.booking,
    required this.onView,
    this.onCancel,
    this.onReview,
  });

  final Booking booking;
  final VoidCallback onView;

  /// Shown for upcoming stays when cancelling is connected.
  final VoidCallback? onCancel;

  /// Shown for completed stays when reviews are connected.
  final VoidCallback? onReview;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final muted = text.bodySmall?.copyWith(color: context.colors.textMuted);
    final mobile = context.isMobile;

    Widget line(IconData icon, String value) => Row(
      children: [
        Icon(icon, size: 16, color: context.colors.textMuted),
        const SizedBox(width: 6),
        Flexible(child: Text(value, style: muted)),
      ],
    );

    final details = Padding(
      padding: const EdgeInsets.all(18),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Wrap(
            spacing: 10,
            runSpacing: 6,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              _StatusChip(booking.status),
              Text('Booking ${booking.reference}', style: muted),
            ],
          ),
          const SizedBox(height: 10),
          Text(booking.hotelName, style: text.titleLarge),
          const SizedBox(height: 6),
          line(Icons.place_outlined, '${booking.area}, ${booking.city}'),
          const SizedBox(height: 4),
          line(
            Icons.calendar_today_outlined,
            '${Formatters.date(booking.checkIn)} – '
            '${Formatters.date(booking.checkOut)} · '
            '${Formatters.count(booking.nights, 'night')}',
          ),
          const SizedBox(height: 4),
          line(
            Icons.people_outline_rounded,
            '${Formatters.count(booking.rooms, 'room')} · '
            '${Formatters.count(booking.guests, 'guest')}',
          ),
          const SizedBox(height: 14),
          Wrap(
            spacing: 16,
            runSpacing: 12,
            alignment: WrapAlignment.spaceBetween,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              Text.rich(
                TextSpan(
                  text: Formatters.inr(booking.totalPrice),
                  style: text.titleMedium,
                  children: [TextSpan(text: ' total', style: muted)],
                ),
              ),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: [
                  if (onCancel case final cancel?
                      when booking.status == BookingStatus.upcoming)
                    TextButton(onPressed: cancel, child: const Text('Cancel')),
                  if (onReview case final review?
                      when booking.status == BookingStatus.completed)
                    TextButton.icon(
                      onPressed: review,
                      icon: const Icon(Icons.star_outline_rounded),
                      label: const Text('Review'),
                    ),
                  CustomButton(
                    label: 'View hotel',
                    compact: true,
                    onPressed: onView,
                  ),
                ],
              ),
            ],
          ),
        ],
      ),
    );
    final photo = AppImage(booking.image, semanticLabel: booking.hotelName);

    return Material(
      color: context.colors.surface,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(AppTheme.radiusLarge),
      ),
      clipBehavior: Clip.antiAlias,
      child: mobile
          ? Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                SizedBox(height: 150, child: photo),
                details,
              ],
            )
          : IntrinsicHeight(
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  SizedBox(width: 220, child: photo),
                  Expanded(child: details),
                ],
              ),
            ),
    );
  }
}

class _StatusChip extends StatelessWidget {
  const _StatusChip(this.status);

  final BookingStatus status;

  @override
  Widget build(BuildContext context) {
    final (label, background, foreground) = switch (status) {
      BookingStatus.upcoming => (
        'Upcoming',
        context.colors.tint,
        context.colors.primary,
      ),
      BookingStatus.completed => (
        'Completed',
        context.colors.mist,
        context.colors.ink,
      ),
      BookingStatus.cancelled => (
        'Cancelled',
        context.colors.errorTint,
        context.colors.error,
      ),
    };
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: background,
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: foreground.withAlpha(60)),
      ),
      child: Text(
        label,
        style: Theme.of(context).textTheme.labelMedium
            ?.copyWith(color: foreground),
      ),
    );
  }
}
