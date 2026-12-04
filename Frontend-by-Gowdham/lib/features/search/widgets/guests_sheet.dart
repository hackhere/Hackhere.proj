import 'package:material_ui/material_ui.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/widgets/custom_button.dart';

/// Bottom sheet for choosing rooms and guests. Closes with (rooms, guests).
class GuestsSheet extends StatefulWidget {
  const GuestsSheet({super.key, required this.rooms, required this.guests});

  final int rooms;
  final int guests;

  @override
  State<GuestsSheet> createState() => _GuestsSheetState();
}

class _GuestsSheetState extends State<GuestsSheet> {
  static const _maxRooms = 6;
  static const _maxGuests = 12;

  late int _rooms = widget.rooms;
  late int _guests = widget.guests;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return SafeArea(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(24, 0, 24, 24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Rooms and guests', style: text.titleLarge),
            const SizedBox(height: 16),
            _Counter(
              label: 'Rooms',
              value: _rooms,
              min: 1,
              max: _maxRooms,
              // Every room needs at least one guest.
              onChanged: (rooms) => setState(() {
                _rooms = rooms;
                if (_guests < rooms) _guests = rooms;
              }),
            ),
            Divider(color: context.colors.line),
            _Counter(
              label: 'Guests',
              value: _guests,
              min: _rooms,
              max: _maxGuests,
              onChanged: (guests) => setState(() => _guests = guests),
            ),
            const SizedBox(height: 24),
            CustomButton(
              label: 'Done',
              expand: true,
              onPressed: () => Navigator.pop(context, (_rooms, _guests)),
            ),
          ],
        ),
      ),
    );
  }
}

class _Counter extends StatelessWidget {
  const _Counter({
    required this.label,
    required this.value,
    required this.min,
    required this.max,
    required this.onChanged,
  });

  final String label;
  final int value;
  final int min;
  final int max;
  final ValueChanged<int> onChanged;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 8),
      child: Row(
        children: [
          Expanded(child: Text(label, style: text.titleMedium)),
          IconButton.outlined(
            tooltip: 'Fewer ${label.toLowerCase()}',
            onPressed: value > min ? () => onChanged(value - 1) : null,
            icon: const Icon(Icons.remove_rounded),
          ),
          SizedBox(
            width: 48,
            child: Text(
              '$value',
              style: text.titleMedium,
              textAlign: TextAlign.center,
            ),
          ),
          IconButton.outlined(
            tooltip: 'More ${label.toLowerCase()}',
            onPressed: value < max ? () => onChanged(value + 1) : null,
            icon: const Icon(Icons.add_rounded),
          ),
        ],
      ),
    );
  }
}
