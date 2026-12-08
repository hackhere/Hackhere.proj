import 'package:material_ui/material_ui.dart';

import '../../../core/api/api_exception.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/utils/responsive.dart';
import '../../../core/widgets/custom_button.dart';
import '../../../core/widgets/sample_data_notice.dart';
import '../../../core/widgets/status_message.dart';
import '../../../core/widgets/when_supported.dart';
import '../../../data/models/chat_message.dart';
import '../../../data/models/hotel.dart';
import '../../../data/models/hotel_details.dart';
import '../../../data/models/hotel_search_query.dart';
import '../../../data/models/tour.dart';
import '../widgets/details_section.dart';
import '../widgets/hotel_assistant.dart';
import '../widgets/hotel_info.dart';
import '../widgets/location_section.dart';
import '../widgets/photo_gallery.dart';
import '../widgets/reviews_section.dart';
import '../widgets/rooms_section.dart';
import '../../tours/widgets/tour_viewer.dart';
import '../../tours/widgets/tours_section.dart';

/// One hotel: photos, 360° and 3D tours, information and rooms, reviews, a
/// map, and an assistant for questions about it. Whoever shows it loads the
/// data.
class HotelDetailsScreen extends StatefulWidget {
  const HotelDetailsScreen({
    super.key,
    required this.hotelId,
    required this.onLoad,
    required this.onLoadReviews,
    required this.onAsk,
    required this.onOpenMaps,
    required this.savedIds,
    required this.onToggleSaved,
    required this.onLoadTours,
    required this.onLoadTour,
    this.onCheckAsk = _askAlways,
    this.onSelectRoom,
    this.title,
    this.query,
    this.sampleData = false,
    this.showMapTiles = true,
    this.viewerBuilder = TourViewer.real,
  });

  static Future<bool> _askAlways(String id) async => true;

  final String hotelId;

  /// Shown in the app bar while the hotel loads, such as its name.
  final String? title;

  /// The search's dates, rooms and guests, when opened from search results.
  final HotelSearchQuery? query;

  final Future<HotelDetails> Function(String id, HotelSearchQuery? query)
  onLoad;

  /// Not in contract v0.5. Failing with [ApiException.notSupported] hides
  /// the reviews.
  final Future<HotelReviews> Function(String id) onLoadReviews;
  final Future<ChatMessage> Function(String id, List<ChatMessage> messages)
  onAsk;

  /// Whether [onAsk] works: not in contract v0.5, so the assistant shows
  /// only when this says yes.
  final Future<bool> Function(String id) onCheckAsk;

  /// The hotel's tours, and one tour's file when its viewer opens.
  final Future<List<TourCard>> Function(String hotelId) onLoadTours;
  final Future<HotelTour> Function(String tourId) onLoadTour;

  /// Opens a link outside the app, such as directions in a maps app.
  final ValueChanged<Uri> onOpenMaps;

  final Set<String> savedIds;
  final ValueChanged<Hotel> onToggleSaved;

  /// Opens the room page. Without it there is no "Choose a room" button.
  final void Function(HotelDetails details, HotelSearchQuery? query)?
  onSelectRoom;

  /// Adds the "sample data" notice, when there is no backend.
  final bool sampleData;

  /// False in tests, which can't download map tiles or run a 3D viewer.
  final bool showMapTiles;
  final TourViewerBuilder viewerBuilder;

  @override
  State<HotelDetailsScreen> createState() => _HotelDetailsScreenState();
}

class _HotelDetailsScreenState extends State<HotelDetailsScreen> {
  late Future<HotelDetails> _details = _load();

  /// Loaded only for hotels with tours.
  Future<List<TourCard>>? _tours;

  /// The first reviews request also tells whether the backend has reviews.
  late final Future<HotelReviews> _reviews = widget.onLoadReviews(
    widget.hotelId,
  );
  bool _reviewsUsed = false;
  late final Future<bool> _askSupported = widget.onCheckAsk(widget.hotelId);

  Future<HotelDetails> _load() => widget.onLoad(widget.hotelId, widget.query);

  /// The reviews section's loader: the request already made, then new ones
  /// when it retries.
  Future<HotelReviews> _loadReviews() {
    if (_reviewsUsed) return widget.onLoadReviews(widget.hotelId);
    _reviewsUsed = true;
    return _reviews;
  }

  @override
  Widget build(BuildContext context) {
    return FutureBuilder(
      future: _details,
      builder: (context, snapshot) {
        final details = snapshot.data;
        final hotel = details?.hotel;
        final saved = hotel != null && widget.savedIds.contains(hotel.id);
        return Scaffold(
          backgroundColor: context.colors.mist,
          appBar: AppBar(
            backgroundColor: context.colors.surface,
            surfaceTintColor: Colors.transparent,
            title: Text(
              hotel?.name ?? widget.title ?? 'Hotel details',
              style: Theme.of(context).textTheme.titleMedium,
              overflow: TextOverflow.ellipsis,
            ),
            actions: [
              if (hotel != null)
                IconButton(
                  tooltip: saved ? 'Remove from wishlist' : 'Save to wishlist',
                  onPressed: () => widget.onToggleSaved(hotel),
                  icon: Icon(
                    saved
                        ? Icons.favorite_rounded
                        : Icons.favorite_border_rounded,
                    color: saved ? Colors.redAccent : null,
                  ),
                ),
              const SizedBox(width: 8),
            ],
          ),
          body: switch (snapshot) {
            AsyncSnapshot(hasError: true, :final error) => _Failed(
              error: error!,
              onRetry: () => setState(() {
                _details = _load();
              }),
            ),
            AsyncSnapshot(hasData: true) => _content(context, details!),
            _ => const Center(child: CircularProgressIndicator()),
          },
        );
      },
    );
  }

  Widget _content(BuildContext context, HotelDetails details) {
    final wide = !context.isMobile;
    final query = widget.query;
    const gap = SizedBox(height: 36);
    return SingleChildScrollView(
      padding: EdgeInsets.fromLTRB(context.gutter, 20, context.gutter, 40),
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
              PhotoGallery(
                photos: details.photos,
                hotelName: details.hotel.name,
                height: wide ? 440 : 260,
              ),
              const SizedBox(height: 20),
              HotelHeader(details: details, hasDates: query != null),
              // Contract v0.5, section 5.1: only when the hotel has tours.
              if (details.has360 || details.has3d) ...[
                gap,
                DetailsSection(
                  title: '360° and 3D',
                  child: _Tours(
                    future: _tours ??= widget.onLoadTours(widget.hotelId),
                    onRetry: () => setState(() {
                      _tours = widget.onLoadTours(widget.hotelId);
                    }),
                    onLoadTour: widget.onLoadTour,
                    viewerBuilder: widget.viewerBuilder,
                  ),
                ),
              ],
              gap,
              DetailsSection(
                title: 'About this hotel',
                child: HotelAbout(details: details),
              ),
              gap,
              DetailsSection(
                title: 'Rooms',
                subtitle: query == null
                    ? 'Usual nightly prices. Search with your dates to check '
                          'availability.'
                    : 'Prices per night for your dates, averaged over the stay.',
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    RoomsList(rooms: details.rooms, guests: query?.guests),
                    if (widget.onSelectRoom != null &&
                        details.rooms.isNotEmpty) ...[
                      const SizedBox(height: 16),
                      CustomButton(
                        label: 'Choose a room',
                        icon: Icons.bed_outlined,
                        onPressed: () =>
                            widget.onSelectRoom!(details, widget.query),
                      ),
                    ],
                  ],
                ),
              ),
              // Not in contract v0.5: hidden while the backend lacks it.
              WhenSupported(
                future: _reviews,
                builder: (context) => Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    gap,
                    DetailsSection(
                      title: 'Reviews',
                      child: ReviewsSection(onLoad: _loadReviews),
                    ),
                  ],
                ),
              ),
              gap,
              DetailsSection(
                title: 'Location',
                child: LocationSection(
                  address: details.address,
                  latitude: details.latitude,
                  longitude: details.longitude,
                  onOpenMaps: widget.onOpenMaps,
                  showTiles: widget.showMapTiles,
                ),
              ),
              // Not in contract v0.5: shown only when the backend has it.
              FutureBuilder(
                future: _askSupported,
                builder: (context, snapshot) => snapshot.data == true
                    ? Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          gap,
                          DetailsSection(
                            title: 'Ask about this hotel',
                            child: HotelAssistant(
                              hotelName: details.hotel.name,
                              onAsk: (messages) =>
                                  widget.onAsk(widget.hotelId, messages),
                              footnote: widget.sampleData
                                  ? "Sample answers: the hotel assistant isn't "
                                        'connected.'
                                  : null,
                            ),
                          ),
                        ],
                      )
                    : const SizedBox.shrink(),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _Failed extends StatelessWidget {
  const _Failed({required this.error, required this.onRetry});

  final Object error;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    final gone = error is ApiException && (error as ApiException).status == 404;
    return Center(
      child: SingleChildScrollView(
        child: gone
            ? StatusMessage(
                icon: Icons.hotel_rounded,
                title: 'This hotel is no longer listed',
                body: 'It may have closed or stopped taking bookings.',
                actionLabel: 'Go back',
                onAction: () => Navigator.of(context).maybePop(),
              )
            : StatusMessage.loadFailed('this hotel', error, onRetry: onRetry),
      ),
    );
  }
}

class _Tours extends StatelessWidget {
  const _Tours({
    required this.future,
    required this.onRetry,
    required this.onLoadTour,
    required this.viewerBuilder,
  });

  final Future<List<TourCard>> future;
  final VoidCallback onRetry;
  final Future<HotelTour> Function(String id) onLoadTour;
  final TourViewerBuilder viewerBuilder;

  @override
  Widget build(BuildContext context) {
    return FutureBuilder(
      future: future,
      builder: (context, snapshot) => switch (snapshot) {
        AsyncSnapshot(hasError: true) => DetailsPanel(
          child: Row(
            children: [
              Icon(Icons.error_outline_rounded, color: context.colors.error),
              const SizedBox(width: 8),
              const Expanded(child: Text("We couldn't load the tours.")),
              TextButton(onPressed: onRetry, child: const Text('Try again')),
            ],
          ),
        ),
        AsyncSnapshot(hasData: true, :final data) when data!.isNotEmpty =>
          ToursSection(
            tours: data,
            onLoadTour: onLoadTour,
            viewerBuilder: viewerBuilder,
          ),
        AsyncSnapshot(hasData: true) => DetailsPanel(
          child: Text(
            'No tours to show right now.',
            style: Theme.of(context).textTheme.bodyMedium,
          ),
        ),
        _ => const SizedBox(
          height: 120,
          child: Center(child: CircularProgressIndicator()),
        ),
      },
    );
  }
}
