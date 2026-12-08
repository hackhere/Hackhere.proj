import 'package:material_ui/material_ui.dart';

import '../../../core/api/api_exception.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/utils/responsive.dart';
import '../../../core/widgets/custom_button.dart';
import '../../../core/widgets/sample_data_notice.dart';
import '../../../core/widgets/status_message.dart';
import '../../../data/models/hotel_details.dart';
import '../../../data/models/hotel_search_query.dart';
import '../../../data/models/room_layout.dart';
import '../../../data/models/tour.dart';
import '../../hotel_details/widgets/details_section.dart';
import '../../tours/widgets/tour_viewer.dart';
import '../widgets/building_floors.dart';
import '../widgets/floor_plan.dart';

enum _View { exterior, interior }

/// What the user picked: the floor and room number when the backend has a
/// floor plan, or null for both when the hotel assigns the room.
typedef RoomPick = ({int? floor, String? roomNumber});

/// After choosing a room type: the hotel's exterior and the room's interior
/// in 3D or 360° (contract v0.5, section 5), then the floors that have this
/// type and the exact room.
///
/// The floor plan isn't in contract v0.5, so it shows only when the backend
/// offers it. With neither a floor plan nor any views, there's nothing to
/// see here: [onSkip] goes straight on to booking.
class PickRoomScreen extends StatefulWidget {
  const PickRoomScreen({
    super.key,
    required this.hotelId,
    required this.hotelName,
    required this.room,
    required this.onLoadLayout,
    required this.onLoadTours,
    required this.onLoadTour,
    required this.onContinue,
    required this.onSkip,
    this.hasTours = true,
    this.query,
    this.sampleData = false,
    this.viewerBuilder = TourViewer.real,
  });

  final String hotelId;
  final String hotelName;

  /// The room type, priced as on the room page.
  final HotelRoom room;
  final HotelSearchQuery? query;

  /// Fails with [ApiException.notSupported] while the backend has no floor
  /// plans.
  final Future<RoomLayout> Function(
    String hotelId,
    String roomId,
    HotelSearchQuery? query,
  )
  onLoadLayout;

  /// The hotel's `has360 || has3d`: without either, tours aren't fetched.
  final bool hasTours;
  final Future<List<TourCard>> Function(String hotelId) onLoadTours;
  final Future<HotelTour> Function(String tourId) onLoadTour;

  /// The user is ready to book [room] with this pick.
  final void Function(HotelRoom room, RoomPick pick) onContinue;

  /// Nothing to show for this room: replace this page with booking.
  final VoidCallback onSkip;

  final bool sampleData;

  /// Tests swap the viewer, which needs a browser.
  final TourViewerBuilder viewerBuilder;

  @override
  State<PickRoomScreen> createState() => _PickRoomScreenState();
}

typedef _Loaded = ({
  RoomLayout? layout,
  TourCard? exterior,
  TourCard? interior,
});

class _PickRoomScreenState extends State<PickRoomScreen> {
  late Future<_Loaded> _loaded = _load();
  _View _view = _View.exterior;
  int? _floor;
  String? _room;
  bool _skipped = false;

  Future<_Loaded> _load() async {
    final layout = widget
        .onLoadLayout(widget.hotelId, widget.room.id, widget.query)
        .then<RoomLayout?>((layout) => layout)
        .catchError(
          (Object _) => null,
          test: (error) => error is ApiException && error.isNotSupported,
        );
    final tours = widget.hasTours
        ? widget.onLoadTours(widget.hotelId)
        : Future.value(const <TourCard>[]);
    // Wait for both together, so a failure in either reaches the caller
    // instead of being reported as unhandled.
    final results = await Future.wait<Object?>([layout, tours]);
    final plan = results[0] as RoomLayout?;
    final list = results[1]! as List<TourCard>;
    final roomId = widget.room.id;
    return (
      layout: plan,
      // A 3D model when there is one, else a 360° photo.
      exterior: list.find(TourKind.model) ?? list.find(TourKind.panorama),
      interior:
          list.find(TourKind.model, roomId: roomId) ??
          list.find(TourKind.panorama, roomId: roomId),
    );
  }

  void _skipOnce() {
    if (_skipped) return;
    _skipped = true;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) widget.onSkip();
    });
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Scaffold(
      backgroundColor: context.colors.mist,
      appBar: AppBar(
        backgroundColor: context.colors.surface,
        surfaceTintColor: Colors.transparent,
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Pick your room', style: text.titleMedium),
            Text(
              '${widget.room.name} · ${widget.hotelName}',
              style: text.bodySmall,
              overflow: TextOverflow.ellipsis,
            ),
          ],
        ),
      ),
      body: FutureBuilder(
        future: _loaded,
        builder: (context, snapshot) {
          final data = snapshot.data;
          if (snapshot.hasError) {
            final error = snapshot.error!;
            return Center(
              child: SingleChildScrollView(
                child: error is ApiException && error.status == 404
                    ? StatusMessage(
                        icon: Icons.bed_outlined,
                        title: 'This room type is no longer offered',
                        body: 'Go back and choose another room.',
                        actionLabel: 'Go back',
                        onAction: () => Navigator.of(context).maybePop(),
                      )
                    : StatusMessage.loadFailed(
                        'this room',
                        error,
                        onRetry: () => setState(() {
                          _loaded = _load();
                        }),
                      ),
              ),
            );
          }
          if (data == null) {
            return const Center(child: CircularProgressIndicator());
          }
          if (data.layout == null &&
              data.exterior == null &&
              data.interior == null) {
            _skipOnce();
            return const Center(child: CircularProgressIndicator());
          }
          return _content(context, data);
        },
      ),
    );
  }

  Widget _content(BuildContext context, _Loaded data) {
    final text = Theme.of(context).textTheme;
    final muted = text.bodyMedium?.copyWith(color: context.colors.textMuted);
    final layout = data.layout;
    final room = layout?.room ?? widget.room;
    final floors = layout?.floors ?? const <RoomFloor>[];
    final anyFree = floors.any((floor) => floor.hasFreeRoom);
    final floor = floors.isEmpty
        ? null
        : floors.firstWhere(
            (floor) => floor.number == _floor,
            orElse: () => floors.firstWhere(
              (floor) => floor.hasFreeRoom,
              orElse: () => floors.first,
            ),
          );
    final picked = floor?.rooms
        .where((unit) => unit.number == _room && unit.available)
        .firstOrNull;
    final hasDates = widget.query != null;
    const gap = SizedBox(height: 32);

    final views = {
      _View.exterior: ?data.exterior,
      _View.interior: ?data.interior,
    };
    final view = views.containsKey(_view) ? _view : views.keys.firstOrNull;

    return SingleChildScrollView(
      padding: EdgeInsets.fromLTRB(context.gutter, 16, context.gutter, 40),
      child: Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 920),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              if (widget.sampleData) ...[
                const SampleDataNotice(),
                const SizedBox(height: 12),
              ],
              Text(room.name, style: text.headlineSmall),
              const SizedBox(height: 4),
              Text(
                layout == null
                    ? 'Look around ${widget.hotelName} before you book.'
                    : 'Look around ${widget.hotelName}, then pick the exact '
                          "room you'd like.",
                style: muted,
              ),
              if (view != null) ...[
                const SizedBox(height: 20),
                DetailsSection(
                  title: 'Look around',
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      if (views.length > 1) ...[
                        SegmentedButton<_View>(
                          segments: const [
                            ButtonSegment(
                              value: _View.exterior,
                              label: Text('Exterior'),
                              icon: Icon(Icons.apartment_rounded),
                            ),
                            ButtonSegment(
                              value: _View.interior,
                              label: Text('Interior'),
                              icon: Icon(Icons.bed_outlined),
                            ),
                          ],
                          selected: {view},
                          onSelectionChanged: (picked) =>
                              setState(() => _view = picked.single),
                        ),
                        const SizedBox(height: 12),
                      ] else
                        Padding(
                          padding: const EdgeInsets.only(bottom: 12),
                          child: Text(
                            view == _View.exterior
                                ? 'The hotel'
                                : 'Inside the ${room.name}',
                            style: text.titleSmall,
                          ),
                        ),
                      TourViewer(
                        key: ValueKey(views[view]!.id),
                        card: views[view]!,
                        onLoad: widget.onLoadTour,
                        viewerBuilder: widget.viewerBuilder,
                      ),
                    ],
                  ),
                ),
              ],
              if (layout != null) ...[
                gap,
                DetailsSection(
                  title: 'Floors with this room',
                  subtitle: _floorsSummary(layout),
                  child: floor == null
                      ? DetailsPanel(
                          child: Text(
                            "The hotel hasn't numbered these rooms yet.",
                            style: muted,
                          ),
                        )
                      : Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            if (!anyFree) ...[
                              _Notice(
                                icon: Icons.event_busy_rounded,
                                text:
                                    'No ${room.name} rooms are free for your '
                                    'stay. Go back to choose another room '
                                    'type.',
                              ),
                              const SizedBox(height: 12),
                            ] else if (!hasDates) ...[
                              const _Notice(
                                icon: Icons.info_outline_rounded,
                                text:
                                    'No dates chosen: every room shows as '
                                    "free. They're checked again for your "
                                    'dates when you book.',
                              ),
                              const SizedBox(height: 12),
                            ],
                            _split(
                              context,
                              BuildingFloors(
                                floorCount: layout.floorCount,
                                withRoomType: {
                                  for (final f in floors) f.number,
                                },
                                selected: floor.number,
                                onSelected: (number) => setState(() {
                                  _floor = number;
                                  _room = null;
                                }),
                              ),
                              FloorPlan(
                                floor: floor,
                                selected: picked?.number,
                                onSelected: (number) =>
                                    setState(() => _room = number),
                              ),
                            ),
                          ],
                        ),
                ),
              ],
              gap,
              _Summary(
                room: room,
                floor: floor,
                unit: picked,
                hasFloorPlan: layout != null,
                hasDates: hasDates,
                onContinue: layout == null
                    ? () => widget.onContinue(room, (
                        floor: null,
                        roomNumber: null,
                      ))
                    : picked == null || floor == null
                    ? null
                    : () => widget.onContinue(room, (
                        floor: floor.number,
                        roomNumber: picked.number,
                      )),
              ),
            ],
          ),
        ),
      ),
    );
  }

  /// The building beside the plan on wide screens, above it on phones.
  Widget _split(BuildContext context, Widget building, Widget plan) {
    if (context.isMobile) {
      return Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [building, const SizedBox(height: 16), plan],
      );
    }
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        SizedBox(width: 220, child: building),
        const SizedBox(width: 20),
        Expanded(child: plan),
      ],
    );
  }

  String _floorsSummary(RoomLayout layout) {
    final numbers = [for (final floor in layout.floors) floor.number];
    if (numbers.isEmpty) return 'Tap a floor, then a room.';
    final which = numbers.length == 1
        ? 'Floor ${numbers.single} has'
        : 'Floors ${numbers.sublist(0, numbers.length - 1).join(', ')} and '
              '${numbers.last} have';
    return '$which this room type, out of '
        '${Formatters.count(layout.floorCount, 'floor')}. '
        'Tap a floor, then a room.';
  }
}

class _Notice extends StatelessWidget {
  const _Notice({required this.icon, required this.text});

  final IconData icon;
  final String text;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: context.colors.notice,
        border: Border.all(color: context.colors.noticeLine),
        borderRadius: BorderRadius.circular(12),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, size: 20),
          const SizedBox(width: 10),
          Expanded(
            child: Text(text, style: Theme.of(context).textTheme.bodyMedium),
          ),
        ],
      ),
    );
  }
}

class _Summary extends StatelessWidget {
  const _Summary({
    required this.room,
    required this.floor,
    required this.unit,
    required this.hasFloorPlan,
    required this.hasDates,
    required this.onContinue,
  });

  final HotelRoom room;
  final RoomFloor? floor;
  final RoomUnit? unit;
  final bool hasFloorPlan;
  final bool hasDates;
  final VoidCallback? onContinue;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final unit = this.unit;
    final String title;
    final String button;
    if (!hasFloorPlan) {
      title = 'The hotel assigns your room';
      button = 'Continue to booking';
    } else if (unit == null) {
      title = 'No room picked yet';
      button = 'Pick a room';
    } else {
      title = 'Room ${unit.number} · Floor ${floor!.number}';
      button = 'Continue with ${unit.number}';
    }
    return DetailsPanel(
      padding: const EdgeInsets.all(20),
      child: Wrap(
        spacing: 16,
        runSpacing: 12,
        alignment: WrapAlignment.spaceBetween,
        crossAxisAlignment: WrapCrossAlignment.center,
        children: [
          Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(title, style: text.titleMedium),
              const SizedBox(height: 2),
              Text(
                '${Formatters.inr(room.pricePerNight)} per night'
                '${hasDates ? ' for your dates' : ''}',
                style: text.bodyMedium?.copyWith(
                  color: context.colors.textMuted,
                ),
              ),
            ],
          ),
          CustomButton(
            label: button,
            icon: onContinue == null ? null : Icons.arrow_forward_rounded,
            onPressed: onContinue,
          ),
        ],
      ),
    );
  }
}
