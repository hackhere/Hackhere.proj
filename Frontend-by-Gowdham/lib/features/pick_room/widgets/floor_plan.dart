import 'package:material_ui/material_ui.dart';

import '../../../core/constants/app_colors.dart';
import '../../../data/models/room_layout.dart';
import '../../hotel_details/widgets/details_section.dart';

/// One floor's rooms of the chosen type, as doors along a corridor. Free
/// rooms can be picked.
class FloorPlan extends StatelessWidget {
  const FloorPlan({
    super.key,
    required this.floor,
    required this.selected,
    required this.onSelected,
  });

  final RoomFloor floor;
  final String? selected;
  final ValueChanged<String> onSelected;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final free = floor.rooms.where((room) => room.available).length;
    final half = (floor.rooms.length / 2).ceil();
    return DetailsPanel(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text('Floor ${floor.number}', style: text.titleMedium),
          const SizedBox(height: 2),
          Text(
            '$free of ${floor.rooms.length} free',
            style: text.bodySmall?.copyWith(color: context.colors.textMuted),
          ),
          const SizedBox(height: 14),
          _Row(
            rooms: floor.rooms.sublist(0, half),
            selected: selected,
            onSelected: onSelected,
          ),
          Container(
            margin: const EdgeInsets.symmetric(vertical: 8),
            padding: const EdgeInsets.symmetric(vertical: 6),
            alignment: Alignment.center,
            decoration: BoxDecoration(
              color: context.colors.mist,
              borderRadius: BorderRadius.circular(6),
            ),
            child: Text(
              'Corridor',
              style: text.labelSmall?.copyWith(color: context.colors.textMuted),
            ),
          ),
          _Row(
            rooms: floor.rooms.sublist(half),
            selected: selected,
            onSelected: onSelected,
          ),
          const SizedBox(height: 12),
          Wrap(
            spacing: 16,
            runSpacing: 6,
            children: [
              _Key(color: context.colors.tint, label: 'Free'),
              _Key(color: context.colors.primary, label: 'Your pick'),
              _Key(color: context.colors.line, label: 'Not free'),
            ],
          ),
        ],
      ),
    );
  }
}

class _Row extends StatelessWidget {
  const _Row({
    required this.rooms,
    required this.selected,
    required this.onSelected,
  });

  final List<RoomUnit> rooms;
  final String? selected;
  final ValueChanged<String> onSelected;

  @override
  Widget build(BuildContext context) {
    return Wrap(
      spacing: 8,
      runSpacing: 8,
      children: [
        for (final room in rooms)
          _Door(
            room: room,
            selected: room.number == selected,
            onTap: room.available ? () => onSelected(room.number) : null,
          ),
      ],
    );
  }
}

class _Door extends StatelessWidget {
  const _Door({required this.room, required this.selected, this.onTap});

  final RoomUnit room;
  final bool selected;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final colors = context.colors;
    final text = Theme.of(context).textTheme;
    final background = selected
        ? colors.primary
        : (room.available ? colors.tint : colors.line);
    final foreground = selected
        ? Colors.white
        : (room.available ? colors.ink : colors.textMuted);
    return Semantics(
      button: room.available,
      selected: selected,
      label: 'Room ${room.number}, ${room.available ? 'free' : 'not free'}',
      excludeSemantics: true,
      child: Material(
        color: background,
        borderRadius: BorderRadius.circular(10),
        child: InkWell(
          onTap: onTap,
          borderRadius: BorderRadius.circular(10),
          child: SizedBox(
            width: 72,
            height: 60,
            child: Column(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                Icon(
                  selected
                      ? Icons.check_circle_rounded
                      : Icons.meeting_room_outlined,
                  size: 20,
                  color: foreground,
                ),
                const SizedBox(height: 2),
                Text(
                  room.number,
                  style: text.labelLarge?.copyWith(color: foreground),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _Key extends StatelessWidget {
  const _Key({required this.color, required this.label});

  final Color color;
  final String label;

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Container(
          width: 14,
          height: 14,
          decoration: BoxDecoration(
            color: color,
            borderRadius: BorderRadius.circular(4),
          ),
        ),
        const SizedBox(width: 6),
        Text(label, style: Theme.of(context).textTheme.bodySmall),
      ],
    );
  }
}
