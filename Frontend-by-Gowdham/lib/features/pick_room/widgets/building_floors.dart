import 'package:material_ui/material_ui.dart';

import '../../../core/constants/app_colors.dart';

/// The building from the side, top floor first and the lobby at the bottom.
/// Floors with the room type are highlighted and can be tapped.
class BuildingFloors extends StatelessWidget {
  const BuildingFloors({
    super.key,
    required this.floorCount,
    required this.withRoomType,
    required this.selected,
    required this.onSelected,
  });

  final int floorCount;
  final Set<int> withRoomType;
  final int? selected;
  final ValueChanged<int> onSelected;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final colors = context.colors;
    return Container(
      padding: const EdgeInsets.fromLTRB(12, 12, 12, 0),
      decoration: BoxDecoration(
        color: colors.surface,
        border: Border.all(color: colors.line),
        borderRadius: const BorderRadius.vertical(top: Radius.circular(16)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          for (var number = floorCount; number >= 1; number--)
            Padding(
              padding: const EdgeInsets.only(bottom: 6),
              child: _Floor(
                number: number,
                hasRoomType: withRoomType.contains(number),
                selected: number == selected,
                onTap: withRoomType.contains(number)
                    ? () => onSelected(number)
                    : null,
              ),
            ),
          Container(
            height: 34,
            alignment: Alignment.center,
            decoration: BoxDecoration(
              color: colors.mist,
              border: Border(top: BorderSide(color: colors.line, width: 3)),
            ),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                Icon(
                  Icons.door_front_door_outlined,
                  size: 18,
                  color: colors.textMuted,
                ),
                const SizedBox(width: 6),
                Text('Lobby', style: text.labelMedium),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _Floor extends StatelessWidget {
  const _Floor({
    required this.number,
    required this.hasRoomType,
    required this.selected,
    required this.onTap,
  });

  final int number;
  final bool hasRoomType;
  final bool selected;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final colors = context.colors;
    final text = Theme.of(context).textTheme;
    final background = selected
        ? colors.primary
        : (hasRoomType ? colors.tint : colors.mist);
    final foreground = selected
        ? Colors.white
        : (hasRoomType ? colors.ink : colors.textMuted);
    return Semantics(
      button: hasRoomType,
      selected: selected,
      label: hasRoomType
          ? 'Floor $number, has this room'
          : 'Floor $number, none of this room',
      excludeSemantics: true,
      child: Material(
        color: background,
        borderRadius: BorderRadius.circular(8),
        child: InkWell(
          onTap: onTap,
          borderRadius: BorderRadius.circular(8),
          child: Container(
            height: 40,
            padding: const EdgeInsets.symmetric(horizontal: 12),
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(8),
              border: Border.all(
                color: hasRoomType ? colors.primary : colors.line,
                width: hasRoomType ? 1.5 : 1,
              ),
            ),
            child: Row(
              children: [
                Expanded(
                  child: Text(
                    'Floor $number',
                    style: text.labelLarge?.copyWith(color: foreground),
                    overflow: TextOverflow.ellipsis,
                  ),
                ),
                // Little windows, lit on floors with this room.
                for (var i = 0; i < 4; i++)
                  Container(
                    width: 8,
                    height: 12,
                    margin: const EdgeInsets.only(left: 4),
                    decoration: BoxDecoration(
                      color: hasRoomType
                          ? (selected ? Colors.white : colors.accent)
                          : colors.line,
                      borderRadius: BorderRadius.circular(2),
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
