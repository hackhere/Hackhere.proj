import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../../../app/theme.dart';
import '../../../core/constants/app_assets.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/constants/app_strings.dart';
import '../../../core/utils/responsive.dart';
import '../../../core/widgets/app_image.dart';
import '../../../core/widgets/section_container.dart';
import '../../../data/models/hotel_search_criteria.dart';
import '../popular_cities.dart';
import 'home_app_bar.dart';
import 'hotel_search_panel.dart';

/// The top of the homepage: a slideshow of the most popular cities behind the
/// search panel. It moves on by itself, or with a swipe; tapping a city's text
/// opens its hotels.
class HeroSection extends StatefulWidget {
  const HeroSection({
    super.key,
    required this.onSearch,
    required this.onOpenCity,
    this.destinations = const [],
    this.cities = const [],
  });

  final ValueChanged<HotelSearchCriteria> onSearch;
  final ValueChanged<String> onOpenCity;
  final List<String> destinations;

  /// Most popular first. Empty while loading: only the welcome slide shows.
  final List<PopularCity> cities;

  static const slideTime = Duration(seconds: 6);

  @override
  State<HeroSection> createState() => _HeroSectionState();
}

class _HeroSectionState extends State<HeroSection> {
  /// Space below the search panel, leaving room for its shadow.
  static const double _bottomSpace = 60;

  /// Height of the light area behind the lower part of the search panel.
  static const double _overlap = _bottomSpace + 120;

  static const _maxCities = 5;
  static const _fade = Duration(milliseconds: 900);

  Timer? _timer;

  /// 0 is the welcome slide, then the cities.
  int _slide = 0;

  List<PopularCity> get _cities => widget.cities.take(_maxCities).toList();

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _restartTimer();
    _loadNextPhoto();
  }

  @override
  void didUpdateWidget(HeroSection old) {
    super.didUpdateWidget(old);
    if (_slide > _cities.length) _slide = 0;
    _loadNextPhoto();
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  /// Slides stay put for people who turned animations off or use a screen
  /// reader; they can still swipe.
  void _restartTimer() {
    _timer?.cancel();
    if (MediaQuery.disableAnimationsOf(context) ||
        MediaQuery.accessibleNavigationOf(context)) {
      return;
    }
    _timer = Timer.periodic(HeroSection.slideTime, (_) {
      // Waits while another page is open on top.
      if (ModalRoute.of(context)?.isCurrent ?? true) _move(1);
    });
  }

  void _move(int by) {
    if (_cities.isEmpty) return;
    setState(() => _slide = (_slide + by) % (_cities.length + 1));
    _loadNextPhoto();
  }

  String _photo(int slide) =>
      slide == 0 ? AppAssets.heroBackground : _cities[slide - 1].photo;

  /// So the next slide fades in whole.
  void _loadNextPhoto() => precacheImage(
    AppImage.provider(_photo((_slide + 1) % (_cities.length + 1))),
    context,
    onError: (_, _) {},
  );

  void _swiped(DragEndDetails details) {
    final speed = details.primaryVelocity ?? 0;
    if (speed == 0) return;
    _move(speed < 0 ? 1 : -1);
    _restartTimer();
  }

  @override
  Widget build(BuildContext context) {
    final topInset = MediaQuery.paddingOf(context).top + HomeAppBar.height;
    final cities = _cities;
    final texts = [
      const _SlideText(
        title: AppStrings.heroTitle,
        subtitle: AppStrings.heroSubtitle,
      ),
      for (final city in cities)
        _SlideText(title: city.title, subtitle: city.subtitle),
    ];

    return Stack(
      children: [
        Positioned.fill(child: ColoredBox(color: context.colors.mist)),
        Positioned.fill(
          bottom: _overlap,
          child: Stack(
            fit: StackFit.expand,
            children: [
              ColoredBox(color: context.colors.primaryFill),
              AnimatedSwitcher(
                duration: _fade,
                // The old photo stays until the new one has covered it.
                switchOutCurve: const Threshold(0),
                layoutBuilder: (current, previous) => Stack(
                  fit: StackFit.expand,
                  children: [...previous, ?current],
                ),
                child: AppImage(
                  _photo(_slide),
                  key: ValueKey(_slide),
                  alignment: const Alignment(0, -1),
                  semanticLabel: _slide == 0
                      ? 'Palm trees and sun loungers on a white sand beach'
                      : cities[_slide - 1].name,
                ),
              ),
              // Keeps the white text readable on bright photos.
              const DecoratedBox(
                decoration: BoxDecoration(
                  gradient: LinearGradient(
                    begin: Alignment.topCenter,
                    end: Alignment.bottomCenter,
                    colors: [
                      Color(0x66000000),
                      Color(0x8C000000),
                      Color(0x33000000),
                    ],
                  ),
                ),
              ),
            ],
          ),
        ),
        SectionContainer(
          padding: EdgeInsets.only(
            top: topInset + (context.isMobile ? 36 : 56),
            bottom: _bottomSpace,
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              GestureDetector(
                behavior: HitTestBehavior.opaque,
                onHorizontalDragEnd: cities.isEmpty ? null : _swiped,
                onTap: _slide == 0
                    ? null
                    : () => widget.onOpenCity(cities[_slide - 1].name),
                child: _FadeUp(
                  // Every slide's text is laid out, so the search panel below
                  // doesn't jump when they differ in height.
                  child: Stack(
                    children: [
                      const SizedBox(width: double.infinity),
                      for (final (i, slideText) in texts.indexed)
                        ExcludeSemantics(
                          excluding: i != _slide,
                          child: AnimatedOpacity(
                            opacity: i == _slide ? 1 : 0,
                            duration: _fade,
                            // The old text goes before the new one comes.
                            curve: i == _slide
                                ? const Interval(0.5, 1)
                                : const Interval(0, 0.5),
                            child: slideText,
                          ),
                        ),
                    ],
                  ),
                ),
              ),
              if (cities.isNotEmpty) ...[
                const SizedBox(height: 16),
                _Dots(count: texts.length, current: _slide),
              ],
              SizedBox(height: context.isMobile ? 24 : 44),
              HotelSearchPanel(
                onSearch: widget.onSearch,
                destinations: widget.destinations,
              ),
            ],
          ),
        ),
      ],
    );
  }
}

class _SlideText extends StatelessWidget {
  const _SlideText({required this.title, required this.subtitle});

  final String title;
  final String subtitle;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final titleStyle = context.isDesktop
        ? text.displayLarge
        : (context.isMobile ? text.displaySmall : text.displayMedium);
    return ConstrainedBox(
      constraints: const BoxConstraints(maxWidth: 700),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Semantics(
            header: true,
            child: Text(
              title,
              style: titleStyle?.copyWith(
                color: Colors.white,
                shadows: AppTheme.photoTextShadows,
              ),
            ),
          ),
          const SizedBox(height: 20),
          ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 540),
            child: Text(
              subtitle,
              style: text.bodyLarge?.copyWith(
                color: Colors.white,
                fontWeight: FontWeight.w500,
                shadows: AppTheme.photoTextShadows,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Which slide is showing.
class _Dots extends StatelessWidget {
  const _Dots({required this.count, required this.current});

  final int count;
  final int current;

  @override
  Widget build(BuildContext context) => Row(
    mainAxisSize: MainAxisSize.min,
    children: [
      for (var i = 0; i < count; i++)
        AnimatedContainer(
          duration: const Duration(milliseconds: 300),
          width: i == current ? 22 : 7,
          height: 7,
          margin: const EdgeInsets.only(right: 6),
          decoration: BoxDecoration(
            color: i == current ? Colors.white : const Color(0x99FFFFFF),
            borderRadius: BorderRadius.circular(4),
          ),
        ),
    ],
  );
}

/// One-off entrance for the headline; skipped when animations are disabled.
class _FadeUp extends StatelessWidget {
  const _FadeUp({required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) {
    if (MediaQuery.disableAnimationsOf(context)) return child;
    return TweenAnimationBuilder<double>(
      tween: Tween(begin: 0, end: 1),
      duration: const Duration(milliseconds: 700),
      curve: Curves.easeOutCubic,
      builder: (_, value, child) => Opacity(
        opacity: value,
        child: Transform.translate(
          offset: Offset(0, 24 * (1 - value)),
          child: child,
        ),
      ),
      child: child,
    );
  }
}
