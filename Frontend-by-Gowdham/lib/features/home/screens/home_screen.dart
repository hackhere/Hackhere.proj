import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../../../app/routes.dart';
import '../../../data/mock_data/hotel_data.dart';
import '../../../data/models/hotel.dart';
import '../home_section.dart';
import '../widgets/ai_assistant_section.dart';
import '../widgets/featured_hotels_section.dart';
import '../widgets/hero_section.dart';
import '../widgets/home_app_bar.dart';
import '../widgets/home_footer.dart';
import '../widgets/home_menu_drawer.dart';
import '../widgets/panorama_experience_section.dart';
import '../widgets/three_d_experience_section.dart';
import '../widgets/why_choose_us_section.dart';

/// Assembles the homepage and owns scrolling and navigation.
class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  final _scaffoldKey = GlobalKey<ScaffoldState>();
  final _scrollController = ScrollController();
  final _preferredLocationFocus = FocusNode();
  final _sectionKeys = {
    for (final section in HomeSection.values) section: GlobalKey(),
  };

  // Notifiers keep scrolling from rebuilding the whole page.
  final _activeSection = ValueNotifier(HomeSection.home);
  final _scrolled = ValueNotifier(false);

  @override
  void initState() {
    super.initState();
    _scrollController.addListener(_onScroll);
  }

  @override
  void dispose() {
    _scrollController.dispose();
    _preferredLocationFocus.dispose();
    _activeSection.dispose();
    _scrolled.dispose();
    super.dispose();
  }

  double get _navHeight =>
      MediaQuery.paddingOf(context).top + HomeAppBar.height;

  /// Distance from the top of the window to the top of [section].
  double? _topOf(HomeSection section) {
    final box =
        _sectionKeys[section]!.currentContext?.findRenderObject() as RenderBox?;
    return box?.localToGlobal(Offset.zero).dy;
  }

  void _onScroll() {
    _scrolled.value = _scrollController.offset > 24;

    // The active section is the last one whose top has passed a line a third
    // of the way down the window.
    final line = MediaQuery.sizeOf(context).height / 3;
    _activeSection.value = HomeSection.values.lastWhere(
      (section) => (_topOf(section) ?? double.infinity) <= line,
      orElse: () => HomeSection.home,
    );
  }

  Future<void> _scrollTo(HomeSection section) async {
    if (section == HomeSection.location) {
      await _scrollTo(HomeSection.home);
      if (mounted) _preferredLocationFocus.requestFocus();
      return;
    }
    final top = _topOf(section);
    if (top == null) return;
    final position = _scrollController.position;
    final target = section == HomeSection.home
        ? 0.0
        : (position.pixels + top - _navHeight).clamp(
            0.0,
            position.maxScrollExtent,
          );
    if (MediaQuery.disableAnimationsOf(context)) {
      _scrollController.jumpTo(target);
    } else {
      await _scrollController.animateTo(
        target,
        duration: const Duration(milliseconds: 650),
        curve: Curves.easeInOutCubic,
      );
    }
  }

  void _open(String route, [Object? arguments]) {
    Navigator.of(context).pushNamed(route, arguments: arguments);
  }

  void _openHotel(Hotel hotel) => _open(AppRoutes.hotelDetails, hotel);
  void _openBookings() => _open(AppRoutes.bookings);
  void _openLogin() => _open(AppRoutes.login);

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      key: _scaffoldKey,
      endDrawer: ValueListenableBuilder(
        valueListenable: _activeSection,
        builder: (_, active, _) => HomeMenuDrawer(
          activeSection: active,
          onSectionSelected: _scrollTo,
          onBookings: _openBookings,
          onLogin: _openLogin,
        ),
      ),
      body: Stack(
        children: [
          SingleChildScrollView(
            controller: _scrollController,
            child: Column(
              children: [
                HeroSection(
                  key: _sectionKeys[HomeSection.home],
                  preferredLocationFocus: _preferredLocationFocus,
                  onSearch: (criteria) =>
                      _open(AppRoutes.searchResults, criteria),
                ),
                FeaturedHotelsSection(
                  key: _sectionKeys[HomeSection.explore],
                  hotels: HotelData.featured,
                  onViewHotel: _openHotel,
                  onViewAll: () => _open(AppRoutes.searchResults),
                ),
                ThreeDExperienceSection(key: _sectionKeys[HomeSection.threeD]),
                const PanoramaExperienceSection(),
                AiAssistantSection(
                  key: _sectionKeys[HomeSection.assistant],
                  onTalk: () => _open(AppRoutes.assistant),
                  onViewHotel: _openHotel,
                ),
                const WhyChooseUsSection(),
                HomeFooter(onOpenPage: (title) => _open(AppRoutes.info, title)),
              ],
            ),
          ),
          Positioned(
            top: 0,
            left: 0,
            right: 0,
            child: ListenableBuilder(
              listenable: Listenable.merge([_activeSection, _scrolled]),
              builder: (_, _) => AnnotatedRegion<SystemUiOverlayStyle>(
                value: _scrolled.value
                    ? SystemUiOverlayStyle.dark
                    : SystemUiOverlayStyle.light,
                child: HomeAppBar(
                  activeSection: _activeSection.value,
                  scrolled: _scrolled.value,
                  onSectionSelected: _scrollTo,
                  onBookings: _openBookings,
                  onLogin: _openLogin,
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
