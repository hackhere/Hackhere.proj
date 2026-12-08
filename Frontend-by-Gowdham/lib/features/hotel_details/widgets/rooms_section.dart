import 'package:material_ui/material_ui.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/utils/formatters.dart';
import '../../../data/models/hotel_details.dart';
import 'details_section.dart';

/// Every room type, with its price and, when dates were given, whether it
/// can be booked.
class RoomsList extends StatelessWidget {
  const RoomsList({super.key, required this.rooms, this.guests});

  final List<HotelRoom> rooms;

  /// Guests searched for, to explain "too small".
  final int? guests;

  @override
  Widget build(BuildContext context) {
    return Column(
      spacing: 12,
      children: [
        for (final room in rooms) _RoomCard(room: room, guests: guests),
      ],
    );
  }
}

class _RoomCard extends StatelessWidget {
  const _RoomCard({required this.room, required this.guests});

  final HotelRoom room;
  final int? guests;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final muted = text.bodyMedium?.copyWith(color: context.colors.textMuted);
    final bookable =
        room.availability == null ||
        room.availability == RoomAvailability.available;
    return Opacity(
      opacity: bookable ? 1 : 0.7,
      child: DetailsPanel(
        child: Wrap(
          spacing: 16,
          runSpacing: 12,
          alignment: WrapAlignment.spaceBetween,
          children: [
            ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 520),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(room.name, style: text.titleMedium),
                  const SizedBox(height: 4),
                  Text(
                    '${room.beds} · up to '
                    '${Formatters.count(room.maxGuests, 'guest')}',
                    style: muted,
                  ),
                  if (room.description != null) ...[
                    const SizedBox(height: 6),
                    Text(room.description!, style: text.bodyMedium),
                  ],
                  const SizedBox(height: 8),
                  Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(
                        room.refundable
                            ? Icons.event_available_outlined
                            : Icons.info_outline_rounded,
                        size: 18,
                        color: room.refundable
                            ? context.colors.primary
                            : context.colors.textMuted,
                      ),
                      const SizedBox(width: 6),
                      Flexible(
                        child: Text(
                          room.cancellationPolicy ??
                              (room.refundable
                                  ? 'Refundable'
                                  : 'Non-refundable'),
                          style: text.bodySmall,
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            ),
            Column(
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                Text(
                  Formatters.inr(room.pricePerNight),
                  style: text.titleLarge,
                ),
                Text('per night', style: text.bodySmall),
                if (room.availability != null) ...[
                  const SizedBox(height: 8),
                  _AvailabilityBadge(room.availability!, guests: guests),
                ],
              ],
            ),
          ],
        ),
      ),
    );
  }
}

class _AvailabilityBadge extends StatelessWidget {
  const _AvailabilityBadge(this.availability, {required this.guests});

  final RoomAvailability availability;
  final int? guests;

  @override
  Widget build(BuildContext context) {
    final good = availability == RoomAvailability.available;
    final label = switch (availability) {
      RoomAvailability.available => 'Available',
      RoomAvailability.soldOut => 'Sold out',
      RoomAvailability.tooSmall =>
        guests == null ? 'Too small' : 'Too small for $guests guests',
      RoomAvailability.unknown => "Can't be booked",
    };
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: good ? context.colors.tint : context.colors.errorTint,
        borderRadius: BorderRadius.circular(999),
      ),
      child: Text(
        label,
        style: Theme.of(context).textTheme.labelMedium?.copyWith(
          color: good ? context.colors.primary : context.colors.error,
        ),
      ),
    );
  }
}
