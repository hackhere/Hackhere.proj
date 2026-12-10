import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../../../app/app_services.dart';
import '../../../app/routes.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/widgets/app_bottom_nav.dart';
import '../../../core/widgets/app_menu_drawer.dart';
import '../../../data/models/hotel.dart';
import '../../../data/models/hotel_search_criteria.dart';
import '../../../data/models/hotel_search_query.dart';
import '../../../data/models/offer.dart';
import '../popular_cities.dart';
import '../widgets/discover_sections.dart';
import '../widgets/hero_section.dart';
import '../widgets/home_app_bar.dart';
import '../widgets/offers_section.dart';

/// Assembles the homepage and owns scrolling and navigation.
///
/// Every screen size uses the same navigation: the menu at the top right and
/// the bar at the bottom.
class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  final _scaffoldKey = GlobalKey<ScaffoldState>();
  final _scrollController = ScrollController();

  // A notifier keeps scrolling from rebuilding the whole page.
  final _scrolled = ValueNotifier(false);

  late final _services = AppScope.of(context);
  late Future<List<Offer>> _offers = _services.content.offers();
  List<String> _destinations = const [];

  /// Tomorrow night, one room for two: prices the homepage's hotel cards.
  static DateTime get _tomorrow =>
      DateUtils.addDaysToDate(DateUtils.dateOnly(DateTime.now()), 1);

  /// Every listed hotel free tomorrow, for the destinations and top stays.
  /// Null while loading; empty when it failed, which hides those sections.
  List<Hotel>? _hotels;

  @override
  void initState() {
    super.initState();
    // Suggestions are optional: if they fail, any destination can be typed.
    _services.content.destinations().then(
      (list) => mounted ? setState(() => _destinations = list) : null,
      onError: (_) {},
    );
    _services.hotels
        .search(
          HotelSearchQuery(
            destination: '',
            checkIn: _tomorrow,
            checkOut: DateUtils.addDaysToDate(_tomorrow, 1),
            rooms: 1,
            guests: 2,
            sort: HotelSort.rating,
          ),
        )
        .then(
          (hotels) => mounted ? setState(() => _hotels = hotels) : null,
          onError: (_) => mounted ? setState(() => _hotels = const []) : null,
        );
    _scrollController.addListener(
      () => _scrolled.value = _scrollController.offset > 24,
    );
  }

  @override
  void dispose() {
    _scrollController.dispose();
    _scrolled.dispose();
    super.dispose();
  }

  Future<void> _scrollToTop() async {
    if (!_scrollController.hasClients) return;
    if (MediaQuery.disableAnimationsOf(context)) {
      _scrollController.jumpTo(0);
    } else {
      await _scrollController.animateTo(
        0,
        duration: const Duration(milliseconds: 650),
        curve: Curves.easeInOutCubic,
      );
    }
  }

  void _open(String route, [Object? arguments]) =>
      AppRoutes.open(context, route, arguments);

  void _openCity(String city) => _open(
    AppRoutes.searchResults,
    HotelSearchCriteria(
      destination: city,
      checkIn: _tomorrow,
      checkOut: DateUtils.addDaysToDate(_tomorrow, 1),
      rooms: 1,
      guests: 2,
    ),
  );

  @override
  Widget build(BuildContext context) {
    final session = AppScope.of(context).session;
    return Scaffold(
      key: _scaffoldKey,
      // Continues the last section's colour on very tall windows.
      backgroundColor: context.colors.mist,
      bottomNavigationBar: AppBottomNav(
        current: AppTab.home,
        onHome: _scrollToTop,
        onSearch: () => AppRoutes.openTab(context, AppRoutes.searchResults),
        onAiChat: () => AppRoutes.openTab(context, AppRoutes.aiChat),
      ),
      endDrawer: AppMenuDrawer(
        onHome: _scrollToTop,
        onOpenPage: _open,
        current: AppRoutes.home,
      ),
      body: Stack(
        children: [
          SingleChildScrollView(
            controller: _scrollController,
            child: Column(
              children: [
                HeroSection(
                  destinations: _destinations,
                  cities: PopularCity.rank(_hotels ?? const []),
                  onOpenCity: _openCity,
                  onSearch: (criteria) =>
                      _open(AppRoutes.searchResults, criteria),
                ),
                DestinationsSection(hotels: _hotels, onOpenCity: _openCity),
                FutureBuilder(
                  future: _offers,
                  builder: (context, snapshot) => OffersSection(
                    offers: snapshot.data,
                    failed: snapshot.hasError,
                    sampleData: _services.usesSampleData,
                    onRetry: () =>
                        setState(() => _offers = _services.content.offers()),
                    // Offers don't filter hotels yet: API_CONTRACT.md, open
                    // question 6.
                    onViewOffer: (_) => _open(AppRoutes.searchResults),
                  ),
                ),
                TopStaysSection(
                  hotels: _hotels,
                  onOpenHotel: (hotel) => _open(AppRoutes.hotelDetails, hotel),
                  onSeeAll: () =>
                      AppRoutes.openTab(context, AppRoutes.searchResults),
                ),
                ExploreFeaturesSection(
                  onExplore: () =>
                      AppRoutes.openTab(context, AppRoutes.searchResults),
                ),
                AiPlannerSection(
                  onOpenChat: () =>
                      AppRoutes.openTab(context, AppRoutes.aiChat),
                ),
              ],
            ),
          ),
          Positioned(
            top: 0,
            left: 0,
            right: 0,
            child: ListenableBuilder(
              listenable: Listenable.merge([_scrolled, session]),
              builder: (_, _) => AnnotatedRegion<SystemUiOverlayStyle>(
                value: _scrolled.value
                    ? SystemUiOverlayStyle.dark
                    : SystemUiOverlayStyle.light,
                child: HomeAppBar(
                  scrolled: _scrolled.value,
                  userName: session.user?.firstName,
                  onLogo: _scrollToTop,
                  onLogin: () => _open(AppRoutes.login),
                  onOpenMenu: () => _scaffoldKey.currentState?.openEndDrawer(),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}
