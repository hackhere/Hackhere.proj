import 'package:material_ui/material_ui.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/utils/amenity_icons.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/widgets/custom_button.dart';
import '../../../data/models/hotel_details.dart';
import '../../../data/models/tour.dart';
import '../../hotel_details/widgets/details_section.dart';
import '../../tours/widgets/tour_viewer.dart';

/// Everything about the room in the middle of the carousel: description,
/// a 360° view when it has one, what's included, cancellation and the button
/// to choose it.
class RoomDetailsPanel extends StatelessWidget {
  const RoomDetailsPanel({
    super.key,
    required this.room,
    required this.hasDates,
    required this.onSelect,
    required this.onLoadTour,
    this.panorama,
    this.guests,
    this.viewerBuilder = TourViewer.real,
  });

  final HotelRoom room;
  final bool hasDates;
  final int? guests;
  final VoidCallback onSelect;

  /// This room's 360° photo (contract v0.5, section 5.2). Without one, the
  /// 360° view is left out.
  final TourCard? panorama;
  final Future<HotelTour> Function(String id) onLoadTour;
  final TourViewerBuilder viewerBuilder;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final panorama = this.panorama;
    return DetailsPanel(
      padding: const EdgeInsets.all(20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(room.name, style: text.headlineSmall),
          const SizedBox(height: 4),
          Text(
            '${room.beds} · up to ${Formatters.count(room.maxGuests, 'guest')}'
            ' per room',
            style: text.bodyMedium?.copyWith(color: context.colors.textMuted),
          ),
          if (room.description != null) ...[
            const SizedBox(height: 10),
            Text(room.description!, style: text.bodyLarge),
          ],
          if (panorama != null) ...[
            const SizedBox(height: 20),
            Text('360° view', style: text.titleMedium),
            const SizedBox(height: 10),
            TourViewer(
              key: ValueKey(panorama.id),
              card: panorama,
              onLoad: onLoadTour,
              viewerBuilder: viewerBuilder,
            ),
          ],
          // Not in contract v0.5: shown only when the backend sends them.
          if (room.inclusions.isNotEmpty) ...[
            const SizedBox(height: 20),
            Text("What's included", style: text.titleMedium),
            const SizedBox(height: 10),
            Wrap(
              spacing: 16,
              runSpacing: 10,
              children: [
                for (final inclusion in room.inclusions)
                  Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(
                        inclusion.icon,
                        size: 20,
                        color: context.colors.primary,
                      ),
                      const SizedBox(width: 6),
                      Flexible(
                        child: Text(inclusion.label, style: text.bodyMedium),
                      ),
                    ],
                  ),
              ],
            ),
          ],
          const SizedBox(height: 20),
          Text('Cancellation', style: text.titleMedium),
          const SizedBox(height: 6),
          Text(
            room.cancellationPolicy ??
                (room.refundable ? 'Refundable.' : 'Non-refundable.'),
            style: text.bodyMedium,
          ),
          const SizedBox(height: 24),
          Wrap(
            spacing: 16,
            runSpacing: 12,
            alignment: WrapAlignment.spaceBetween,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    Formatters.inr(room.pricePerNight),
                    style: text.headlineSmall?.copyWith(
                      color: context.colors.primary,
                    ),
                  ),
                  Text(
                    hasDates
                        ? 'per night for your dates, one room'
                        : 'usual price per night, one room',
                    style: text.bodySmall,
                  ),
                ],
              ),
              CustomButton(
                label: _buttonLabel,
                icon: room.bookable ? Icons.arrow_forward_rounded : null,
                onPressed: room.bookable ? onSelect : null,
              ),
            ],
          ),
        ],
      ),
    );
  }

  String get _buttonLabel => switch (room.availability) {
    null || RoomAvailability.available => 'Select this room',
    RoomAvailability.soldOut => 'Sold out for your dates',
    RoomAvailability.tooSmall =>
      guests == null ? 'Too small' : 'Too small for $guests guests',
    RoomAvailability.unknown => "Can't be booked",
  };
}
