import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/utils/responsive.dart';
import '../../../core/widgets/app_bottom_nav.dart';
import '../../../core/widgets/app_menu_drawer.dart';
import '../../../core/widgets/sample_data_notice.dart';
import '../../../data/models/hotel.dart';
import '../../../data/models/hotel_search_criteria.dart';
import '../../../data/models/hotel_search_query.dart';
import '../widgets/filter_panel.dart';
import '../widgets/hotel_result_card.dart';
import '../widgets/results_toolbar.dart';
import '../widgets/search_header.dart';
import '../widgets/search_states.dart';

/// Hotel search page: a search bar, filters, sorting and results. Whoever
/// shows it runs the search through [onSearch].
class SearchScreen extends StatefulWidget {
  const SearchScreen({
    super.key,
    required this.onSearch,
    required this.onViewHotel,
    required this.onShowMap,
    required this.onHome,
    required this.onAiChat,
    required this.onOpenPage,
    required this.savedIds,
    required this.onToggleSaved,
    this.initial,
    this.sampleData = false,
  });

  /// Gets the hotels for a query, already filtered and sorted.
  /// Throw to show the user an error.
  final Future<List<Hotel>> Function(HotelSearchQuery query) onSearch;

  /// Called with the hotel and the dates and guests it was searched for.
  final void Function(Hotel hotel, HotelSearchQuery query) onViewHotel;

  /// The Map button: called with the results on screen, in their order, and
  /// the query that found them.
  final void Function(List<Hotel> hotels, HotelSearchQuery query) onShowMap;

  /// The Home and AI Chat buttons in the bottom bar.
  final VoidCallback onHome;
  final VoidCallback onAiChat;

  /// Called with the route of a page picked from the menu.
  final ValueChanged<String> onOpenPage;

  /// Ids of the hotels in the wishlist, shown with a filled heart.
  final Set<String> savedIds;

  /// A heart was tapped.
  final ValueChanged<Hotel> onToggleSaved;

  /// Adds the "sample data" notice, when there is no backend.
  final bool sampleData;

  /// What was searched on the homepage, if anything.
  final HotelSearchCriteria? initial;

  @override
  State<SearchScreen> createState() => _SearchScreenState();
}

class _SearchScreenState extends State<SearchScreen> {
  static final _today = DateUtils.dateOnly(DateTime.now());

  late String _destination = widget.initial?.destination ?? '';
  late DateTime _checkIn =
      widget.initial?.checkIn ?? DateUtils.addDaysToDate(_today, 1);
  late DateTime _checkOut =
      widget.initial?.checkOut ?? DateUtils.addDaysToDate(_today, 2);
  late int _rooms = widget.initial?.rooms ?? 1;
  late int _guests = widget.initial?.guests ?? 2;
  late String _near = widget.initial?.preferredLocation ?? '';
  HotelFilters _filters = const HotelFilters();
  HotelSort _sort = HotelSort.recommended;

  List<Hotel> _results = const [];
  bool _loading = true;
  bool _failed = false;
  final _scrollController = ScrollController();

  /// Only the newest search may update the page.
  int _latestRequest = 0;

  HotelSearchQuery get _query => HotelSearchQuery(
    destination: _destination,
    checkIn: _checkIn,
    checkOut: _checkOut,
    rooms: _rooms,
    guests: _guests,
    filters: _filters,
    sort: _sort,
    near: _near,
  );

  /// "Near baga beach", but not "Near near the beach".
  String get _nearLabel => _near.toLowerCase().startsWith('near ')
      ? '${_near[0].toUpperCase()}${_near.substring(1)}'
      : 'Near $_near';

  @override
  void initState() {
    super.initState();
    _search();
  }

  @override
  void dispose() {
    _scrollController.dispose();
    super.dispose();
  }

  void _scrollToTop() {
    if (!_scrollController.hasClients) return;
    _scrollController.animateTo(
      0,
      duration: const Duration(milliseconds: 400),
      curve: Curves.easeOutCubic,
    );
  }

  Future<void> _search() async {
    final request = ++_latestRequest;
    setState(() {
      _loading = true;
      _failed = false;
    });
    try {
      final results = await widget.onSearch(_query);
      if (!mounted || request != _latestRequest) return;
      setState(() {
        _results = results;
        _loading = false;
      });
    } catch (_) {
      if (!mounted || request != _latestRequest) return;
      setState(() {
        _failed = true;
        _loading = false;
      });
    }
  }

  void _update(VoidCallback change) {
    setState(change);
    _search();
  }

  Future<void> _openFilterSheet() async {
    final applied = await showModalBottomSheet<HotelFilters>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      backgroundColor: context.colors.surface,
      builder: (_) => FilterSheet(initial: _filters),
    );
    if (applied != null) _update(() => _filters = applied);
  }

  @override
  Widget build(BuildContext context) {
    final wide = context.isDesktop;

    return Scaffold(
      backgroundColor: context.colors.mist,
      appBar: AppBar(
        backgroundColor: context.colors.surface,
        surfaceTintColor: Colors.transparent,
        automaticallyImplyLeading: false,
        titleSpacing: context.gutter,
        title: Text(
          'Search hotels',
          style: Theme.of(context).textTheme.titleMedium,
        ),
        actions: [
          Builder(
            builder: (context) => IconButton(
              tooltip: 'Open menu',
              onPressed: () => Scaffold.of(context).openEndDrawer(),
              iconSize: 28,
              icon: const Icon(Icons.menu_rounded),
            ),
          ),
          const SizedBox(width: 8),
        ],
      ),
      endDrawer: AppMenuDrawer(
        onHome: widget.onHome,
        onOpenPage: widget.onOpenPage,
      ),
      bottomNavigationBar: AppBottomNav(
        current: AppTab.search,
        onHome: widget.onHome,
        // Already here: back to the top of the results.
        onSearch: _scrollToTop,
        onAiChat: widget.onAiChat,
      ),
      body: Column(
        children: [
          SearchHeader(
            destination: _destination,
            checkIn: _checkIn,
            checkOut: _checkOut,
            rooms: _rooms,
            guests: _guests,
            onDestinationChanged: (value) =>
                _update(() => _destination = value),
            onDatesChanged: (range) => _update(() {
              _checkIn = range.start;
              _checkOut = range.end;
            }),
            onGuestsChanged: (rooms, guests) => _update(() {
              _rooms = rooms;
              _guests = guests;
            }),
          ),
          Expanded(
            child: Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 1240),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    if (wide)
                      SizedBox(
                        width: 300,
                        child: SingleChildScrollView(
                          padding: const EdgeInsets.fromLTRB(48, 24, 16, 24),
                          child: FilterPanel(
                            filters: _filters,
                            onChanged: (filters) =>
                                _update(() => _filters = filters),
                          ),
                        ),
                      ),
                    Expanded(child: _resultsArea(context, wide)),
                  ],
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _resultsArea(BuildContext context, bool wide) {
    final query = _query;
    final Widget body;
    if (_loading) {
      body = const LoadingResults();
    } else if (_failed) {
      body = SearchMessage.error(onRetry: _search);
    } else if (_results.isEmpty) {
      body = _filters.activeCount > 0
          ? SearchMessage.noMatches(
              onAction: () => _update(() => _filters = const HotelFilters()),
              actionLabel: 'Clear filters',
            )
          : SearchMessage.noMatches(
              onAction: () => _update(() => _destination = ''),
              actionLabel: 'Show all destinations',
            );
    } else {
      body = Column(
        spacing: 16,
        children: [
          for (final hotel in _results)
            HotelResultCard(
              hotel: hotel,
              nights: query.nights,
              rooms: query.rooms,
              saved: widget.savedIds.contains(hotel.id),
              onToggleSaved: () => widget.onToggleSaved(hotel),
              onView: () => widget.onViewHotel(hotel, query),
            ),
        ],
      );
    }

    return ListView(
      controller: _scrollController,
      padding: EdgeInsets.fromLTRB(
        wide ? 16 : context.gutter,
        20,
        wide ? 48 : context.gutter,
        32,
      ),
      children: [
        if (widget.sampleData) ...[
          const Align(
            alignment: AlignmentDirectional.centerStart,
            child: SampleDataNotice(),
          ),
          const SizedBox(height: 12),
        ],
        if (_near.isNotEmpty) ...[
          Align(
            alignment: AlignmentDirectional.centerStart,
            child: InputChip(
              avatar: const Icon(Icons.near_me_outlined, size: 18),
              label: Text(_nearLabel),
              onDeleted: () => _update(() => _near = ''),
              deleteButtonTooltipMessage: 'Remove preferred location',
            ),
          ),
          // The place wasn't recognised, or every stay is too far from it.
          if (!_loading &&
              !_failed &&
              !widget.sampleData &&
              _results.isNotEmpty &&
              _results.every((hotel) => hotel.nearby == null)) ...[
            const SizedBox(height: 8),
            Text(
              'None of these stays are near "$_near", so they are in the '
              'usual order.',
              style: Theme.of(context).textTheme.bodySmall
                  ?.copyWith(color: context.colors.textMuted),
            ),
          ],
          const SizedBox(height: 12),
        ],
        ResultsToolbar(
          count: _loading || _failed ? null : _results.length,
          loading: _loading,
          destination: _destination,
          sort: _sort,
          onSortChanged: (sort) => _update(() => _sort = sort),
          // Desktop has the filters beside the results instead.
          activeFilters: wide ? null : _filters.activeCount,
          onOpenFilters: _openFilterSheet,
          // Nothing to map while loading, after an error, or with no results.
          onShowMap: _loading || _failed || _results.isEmpty
              ? null
              : () => widget.onShowMap(_results, query),
        ),
        const SizedBox(height: 16),
        body,
      ],
    );
  }
}
