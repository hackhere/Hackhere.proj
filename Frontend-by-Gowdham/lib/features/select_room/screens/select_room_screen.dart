import 'package:material_ui/material_ui.dart';

import '../../../core/api/api_exception.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/utils/responsive.dart';
import '../../../core/widgets/sample_data_notice.dart';
import '../../../core/widgets/status_message.dart';
import '../../../data/models/chat_message.dart';
import '../../../data/models/hotel_details.dart';
import '../../../data/models/hotel_search_query.dart';
import '../../hotel_details/widgets/details_section.dart';
import '../../../data/models/tour.dart';
import '../../hotel_details/widgets/hotel_assistant.dart';
import '../../tours/widgets/tour_viewer.dart';
import '../room_filters.dart';
import '../widgets/inclusion_bar.dart';
import '../widgets/room_carousel.dart';
import '../widgets/room_details_panel.dart';
import '../widgets/room_filter_sheet.dart';
import '../widgets/stay_bar.dart';

/// Choosing a room at one hotel: what's included along the top, the room
/// types in boxes that slide sideways, the chosen room's details with a 360°
/// view, and an assistant at the end.
class SelectRoomScreen extends StatefulWidget {
  const SelectRoomScreen({
    super.key,
    required this.hotelId,
    required this.hotelName,
    required this.onLoad,
    required this.onAsk,
    required this.onSelect,
    required this.onLoadTours,
    required this.onLoadTour,
    this.onCheckAsk = _askAlways,
    this.query,
    this.sampleData = false,
    this.viewerBuilder = TourViewer.real,
  });

  static Future<bool> _askAlways(String id) async => true;

  final String hotelId;
  final String hotelName;

  /// The dates, rooms and guests to price, if the user has chosen them.
  final HotelSearchQuery? query;

  final Future<HotelDetails> Function(String id, HotelSearchQuery? query)
  onLoad;
  final Future<ChatMessage> Function(String id, List<ChatMessage> messages)
  onAsk;

  /// The user chose [room]. [query] is null when no dates were picked.
  final void Function(HotelDetails details, HotelRoom room, HotelSearchQuery? q)
  onSelect;

  /// Whether [onAsk] works: not in contract v0.5, so the assistant shows
  /// only when this says yes.
  final Future<bool> Function(String id) onCheckAsk;

  /// The hotel's tours, and one tour's file when its viewer opens.
  final Future<List<TourCard>> Function(String hotelId) onLoadTours;
  final Future<HotelTour> Function(String tourId) onLoadTour;

  final bool sampleData;

  /// Tests swap the 360° viewer, which draws with the GPU.
  final TourViewerBuilder viewerBuilder;

  static const suggestions = [
    'Which rooms include breakfast?',
    'Which room suits a family of four?',
    'Can I cancel for free?',
    'What time is check-in?',
  ];

  @override
  State<SelectRoomScreen> createState() => _SelectRoomScreenState();
}

class _SelectRoomScreenState extends State<SelectRoomScreen> {
  late HotelSearchQuery? _query = widget.query;
  late Future<HotelDetails> _details = _load();
  late final Future<bool> _askSupported = widget.onCheckAsk(widget.hotelId);

  /// Loaded once, and only for hotels with 360° photos.
  Future<List<TourCard>>? _tours;
  RoomFilters _filters = const RoomFilters();
  int _index = 0;

  Future<HotelDetails> _load() => widget.onLoad(widget.hotelId, _query);

  void _changeStay(HotelSearchQuery query) {
    setState(() {
      _query = query;
      _details = _load();
    });
  }

  void _changeFilters(RoomFilters filters) {
    setState(() {
      _filters = filters;
      _index = 0;
    });
  }

  Future<void> _openFilters(List<HotelRoom> rooms) async {
    final prices = [for (final room in rooms) room.pricePerNight];
    final picked = await showModalBottomSheet<RoomFilters>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      showDragHandle: true,
      builder: (_) => RoomFilterSheet(
        initial: _filters,
        lowestPrice: prices.reduce((a, b) => a < b ? a : b),
        highestPrice: prices.reduce((a, b) => a > b ? a : b),
        largestRoom: rooms
            .map((room) => room.maxGuests)
            .reduce((a, b) => a > b ? a : b),
        hasDates: _query != null,
      ),
    );
    if (picked != null && mounted) _changeFilters(picked);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: context.colors.mist,
      appBar: AppBar(
        backgroundColor: context.colors.surface,
        surfaceTintColor: Colors.transparent,
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Choose a room',
              style: Theme.of(context).textTheme.titleMedium,
            ),
            Text(
              widget.hotelName,
              style: Theme.of(context).textTheme.bodySmall,
              overflow: TextOverflow.ellipsis,
            ),
          ],
        ),
      ),
      body: FutureBuilder(
        future: _details,
        builder: (context, snapshot) => switch (snapshot) {
          AsyncSnapshot(hasError: true, :final error) => Center(
            child: SingleChildScrollView(
              child: error is ApiException && error.status == 404
                  ? StatusMessage(
                      icon: Icons.hotel_rounded,
                      title: 'This hotel is no longer listed',
                      body: 'It may have closed or stopped taking bookings.',
                      actionLabel: 'Go back',
                      onAction: () => Navigator.of(context).maybePop(),
                    )
                  : StatusMessage.loadFailed(
                      'the rooms',
                      error!,
                      onRetry: () => setState(() {
                        _details = _load();
                      }),
                    ),
            ),
          ),
          AsyncSnapshot(hasData: true, :final data) => _content(
            context,
            data!,
            reloading: snapshot.connectionState == ConnectionState.waiting,
          ),
          _ => const Center(child: CircularProgressIndicator()),
        },
      ),
    );
  }

  Widget _content(
    BuildContext context,
    HotelDetails details, {
    required bool reloading,
  }) {
    final text = Theme.of(context).textTheme;
    final all = details.rooms;
    final rooms = _filters.apply(all);
    final index = rooms.isEmpty ? 0 : _index.clamp(0, rooms.length - 1);
    final offered = [
      for (final inclusion in RoomInclusion.values)
        if (all.any((room) => room.inclusions.contains(inclusion))) inclusion,
    ];
    final query = _query;
    const gap = SizedBox(height: 28);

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
              StayBar(
                query: query,
                destination: details.hotel.city,
                onChanged: _changeStay,
              ),
              const SizedBox(height: 12),
              InclusionBar(
                offered: offered,
                anyRefundable: all.any((room) => room.refundable),
                filters: _filters,
                onChanged: _changeFilters,
                onOpenFilters: all.isEmpty ? () {} : () => _openFilters(all),
              ),
              const SizedBox(height: 16),
              if (reloading) const LinearProgressIndicator(minHeight: 2),
              Text(
                _filters.isEmpty
                    ? '${Formatters.count(all.length, 'room type')}. '
                          'Swipe to see each one.'
                    : '${rooms.length} of ${Formatters.count(all.length, 'room type')} match.',
                style: text.bodyMedium?.copyWith(
                  color: context.colors.textMuted,
                ),
              ),
              const SizedBox(height: 12),
              if (rooms.isEmpty)
                DetailsPanel(
                  child: StatusMessage(
                    icon: Icons.bed_outlined,
                    title: all.isEmpty
                        ? 'No rooms listed'
                        : 'No rooms match these filters',
                    body: all.isEmpty
                        ? "This hotel hasn't listed its rooms yet."
                        : 'Try removing a filter.',
                    actionLabel: all.isEmpty ? null : 'Clear filters',
                    onAction: all.isEmpty
                        ? null
                        : () => _changeFilters(const RoomFilters()),
                  ),
                )
              else ...[
                RoomCarousel(
                  // A new set of rooms starts again at the first.
                  key: ValueKey(rooms.map((room) => room.id).join(',')),
                  rooms: rooms,
                  fallbackImage: details.hotel.image,
                  index: index,
                  guests: query?.guests,
                  onChanged: (index) => setState(() => _index = index),
                ),
                const SizedBox(height: 20),
                FutureBuilder(
                  // Rooms' 360° photos come from the hotel's tours.
                  future: details.has360
                      ? _tours ??= widget.onLoadTours(widget.hotelId)
                      : null,
                  builder: (context, tours) => RoomDetailsPanel(
                    room: rooms[index],
                    hasDates: query != null,
                    guests: query?.guests,
                    panorama: tours.data?.find(
                      TourKind.panorama,
                      roomId: rooms[index].id,
                    ),
                    onLoadTour: widget.onLoadTour,
                    viewerBuilder: widget.viewerBuilder,
                    onSelect: () =>
                        widget.onSelect(details, rooms[index], query),
                  ),
                ),
              ],
              // Not in contract v0.5: shown only when the backend has it.
              FutureBuilder(
                future: _askSupported,
                builder: (context, supported) => supported.data != true
                    ? const SizedBox.shrink()
                    : Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          gap,
                          DetailsSection(
                            title: 'Ask about the rooms',
                            child: HotelAssistant(
                              hotelName: details.hotel.name,
                              intro:
                                  'Not sure which room to pick? Ask about '
                                  "beds, what's included, prices or "
                                  'cancellation.',
                              suggestions: SelectRoomScreen.suggestions,
                              onAsk: (messages) =>
                                  widget.onAsk(widget.hotelId, messages),
                              footnote: widget.sampleData
                                  ? "Sample answers: the hotel assistant "
                                        "isn't connected."
                                  : null,
                            ),
                          ),
                        ],
                      ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
