import 'package:material_ui/material_ui.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/utils/amenity_icons.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/utils/responsive.dart';
import '../../../core/widgets/app_image.dart';
import '../../../data/models/hotel_details.dart';

/// Room types as boxes in a row: slide sideways, tap a box, or use the
/// arrows to move to the next one. The box in the middle is the current room.
class RoomCarousel extends StatefulWidget {
  const RoomCarousel({
    super.key,
    required this.rooms,
    required this.fallbackImage,
    required this.index,
    required this.onChanged,
    this.guests,
  });

  final List<HotelRoom> rooms;

  /// Shown for rooms without photos: the hotel's cover.
  final String fallbackImage;
  final int index;
  final ValueChanged<int> onChanged;

  /// Guests asked for, to explain "too small".
  final int? guests;

  static const height = 360.0;

  @override
  State<RoomCarousel> createState() => _RoomCarouselState();
}

class _RoomCarouselState extends State<RoomCarousel> {
  PageController? _pages;
  double? _fraction;

  @override
  void dispose() {
    _pages?.dispose();
    super.dispose();
  }

  /// Neighbouring boxes peek in from the sides; more show on wide screens.
  PageController _controllerFor(double fraction) {
    if (_pages == null || _fraction != fraction) {
      _pages?.dispose();
      _fraction = fraction;
      _pages = PageController(
        viewportFraction: fraction,
        initialPage: widget.index,
      );
    }
    return _pages!;
  }

  void _go(int index) => _pages?.animateToPage(
    index,
    duration: const Duration(milliseconds: 350),
    curve: Curves.easeOutCubic,
  );

  @override
  Widget build(BuildContext context) {
    final width = context.screenWidth;
    final fraction = width < 500 ? 0.86 : (width < 900 ? 0.6 : 0.4);
    final pages = _controllerFor(fraction);
    final rooms = widget.rooms;
    final text = Theme.of(context).textTheme;

    return Column(
      children: [
        SizedBox(
          height: RoomCarousel.height,
          child: PageView.builder(
            controller: pages,
            itemCount: rooms.length,
            onPageChanged: widget.onChanged,
            itemBuilder: (context, index) {
              final current = index == widget.index;
              return AnimatedScale(
                scale: current ? 1 : 0.92,
                duration: const Duration(milliseconds: 200),
                child: Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 6),
                  child: RoomBox(
                    room: rooms[index],
                    image: rooms[index].photos.isEmpty
                        ? widget.fallbackImage
                        : rooms[index].photos.first.image,
                    current: current,
                    guests: widget.guests,
                    onTap: current ? null : () => _go(index),
                  ),
                ),
              );
            },
          ),
        ),
        const SizedBox(height: 12),
        Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            IconButton(
              tooltip: 'Previous room',
              onPressed: widget.index > 0 ? () => _go(widget.index - 1) : null,
              icon: const Icon(Icons.chevron_left_rounded),
            ),
            Text(
              'Room ${widget.index + 1} of ${rooms.length}',
              style: text.labelMedium,
            ),
            IconButton(
              tooltip: 'Next room',
              onPressed: widget.index < rooms.length - 1
                  ? () => _go(widget.index + 1)
                  : null,
              icon: const Icon(Icons.chevron_right_rounded),
            ),
          ],
        ),
      ],
    );
  }
}

/// One room type: photo, name, beds, what's included, price and whether it
/// can be booked.
class RoomBox extends StatelessWidget {
  const RoomBox({
    super.key,
    required this.room,
    required this.image,
    required this.current,
    this.guests,
    this.onTap,
  });

  final HotelRoom room;
  final String image;
  final bool current;
  final int? guests;
  final VoidCallback? onTap;

  static const _maxIcons = 4;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final extra = room.inclusions.length - _maxIcons;
    return Semantics(
      selected: current,
      button: onTap != null,
      child: Material(
        color: context.colors.surface,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(20),
          side: BorderSide(
            color: current ? context.colors.primary : context.colors.line,
            width: current ? 2 : 1,
          ),
        ),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: onTap,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              SizedBox(
                height: 150,
                width: double.infinity,
                child: Stack(
                  fit: StackFit.expand,
                  children: [
                    AppImage(image),
                    if (room.availability != null)
                      Positioned(
                        top: 10,
                        left: 10,
                        child: AvailabilityBadge(
                          room.availability!,
                          guests: guests,
                        ),
                      ),
                  ],
                ),
              ),
              Expanded(
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(16, 12, 16, 14),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        room.name,
                        style: text.titleMedium,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                      ),
                      const SizedBox(height: 2),
                      Text(
                        '${room.beds} · up to '
                        '${Formatters.count(room.maxGuests, 'guest')}',
                        style: text.bodySmall?.copyWith(
                          color: context.colors.textMuted,
                        ),
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                      ),
                      const SizedBox(height: 10),
                      Wrap(
                        spacing: 6,
                        runSpacing: 6,
                        children: [
                          for (final inclusion in room.inclusions.take(
                            _maxIcons,
                          ))
                            Tooltip(
                              message: inclusion.label,
                              child: Icon(
                                inclusion.icon,
                                size: 20,
                                color: context.colors.primary,
                                semanticLabel: inclusion.label,
                              ),
                            ),
                          if (extra > 0)
                            Text('+$extra', style: text.labelMedium),
                        ],
                      ),
                      const Spacer(),
                      // On narrow phones "Free cancellation" drops below.
                      Wrap(
                        spacing: 12,
                        runSpacing: 2,
                        alignment: WrapAlignment.spaceBetween,
                        crossAxisAlignment: WrapCrossAlignment.end,
                        children: [
                          Text.rich(
                            TextSpan(
                              children: [
                                TextSpan(
                                  text: Formatters.inr(room.pricePerNight),
                                  style: text.titleLarge?.copyWith(
                                    color: context.colors.primary,
                                  ),
                                ),
                                TextSpan(
                                  text: ' / night',
                                  style: text.bodySmall,
                                ),
                              ],
                            ),
                          ),
                          if (room.refundable)
                            Text(
                              'Free cancellation',
                              style: text.labelSmall?.copyWith(
                                color: context.colors.primary,
                              ),
                            ),
                        ],
                      ),
                    ],
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// Available, Sold out, or Too small, as a small coloured label.
class AvailabilityBadge extends StatelessWidget {
  const AvailabilityBadge(this.availability, {super.key, this.guests});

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
