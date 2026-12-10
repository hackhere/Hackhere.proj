import 'package:material_ui/material_ui.dart';

import '../../../app/routes.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/widgets/app_page_scaffold.dart';
import '../../../core/widgets/sample_data_notice.dart';
import '../../../core/widgets/status_message.dart';
import '../../../data/models/booking.dart';
import '../../../data/models/checkout.dart';
import '../../search/widgets/search_states.dart';
import '../widgets/booking_card.dart';
import '../widgets/booking_dialogs.dart';

/// My bookings: upcoming stays, and past ones (completed or cancelled).
class BookingsScreen extends StatefulWidget {
  const BookingsScreen({
    super.key,
    required this.onLoad,
    required this.onViewHotel,
    required this.onFindHotels,
    required this.onLogIn,
    required this.navigation,
    this.needsLogin = false,
    this.sampleData = false,
    this.onPreviewCancel,
    this.onCancel,
    this.onLoadReview,
    this.onWriteReview,
  });

  /// Cancelling and reviewing, when connected to the backend.
  final Future<CancellationPreview> Function(String id)? onPreviewCancel;
  final Future<void> Function(String id)? onCancel;
  final Future<MyReview?> Function(String id)? onLoadReview;
  final Future<void> Function(String id, int rating, String text)?
  onWriteReview;

  /// Gets the user's bookings. Throw to show an error.
  final Future<List<Booking>> Function() onLoad;
  final ValueChanged<Booking> onViewHotel;
  final VoidCallback onFindHotels;
  final VoidCallback onLogIn;
  final AppNavigation navigation;

  /// Shows a login prompt instead of loading.
  final bool needsLogin;

  /// Adds the "sample data" notice, when there is no backend.
  final bool sampleData;

  @override
  State<BookingsScreen> createState() => _BookingsScreenState();
}

class _BookingsScreenState extends State<BookingsScreen> {
  List<Booking>? _bookings;
  Object? _error;

  @override
  void initState() {
    super.initState();
    if (!widget.needsLogin) _load();
  }

  Future<void> _load() async {
    setState(() => _error = null);
    try {
      final bookings = await widget.onLoad();
      if (mounted) setState(() => _bookings = bookings);
    } catch (error) {
      if (!mounted) return;
      setState(() => _error = error);
      // Pull to refresh failed: keep the list that is already shown.
      if (_bookings != null) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text("Couldn't refresh your bookings.")),
        );
      }
    }
  }

  Future<void> _cancel(Booking booking) async {
    final cancelled = await confirmCancellation(
      context,
      booking: booking,
      onPreview: widget.onPreviewCancel!,
      onCancel: widget.onCancel!,
    );
    if (!cancelled || !mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(content: Text('Booking ${booking.reference} is cancelled.')),
    );
    await _load();
  }

  Future<void> _review(Booking booking) async {
    final sent = await writeReview(
      context,
      booking: booking,
      onLoad: widget.onLoadReview!,
      onSend: widget.onWriteReview!,
    );
    if (!sent || !mounted) return;
    ScaffoldMessenger.of(context)
        .showSnackBar(const SnackBar(content: Text('Thanks for your review!')));
  }

  Future<void> _retry() async {
    setState(() => _bookings = null);
    await _load();
  }

  @override
  Widget build(BuildContext context) {
    if (widget.needsLogin) {
      return AppPageScaffold(
        title: 'My bookings',
        route: AppRoutes.bookings,
        navigation: widget.navigation,
        body: PageColumn(
          children: [
            StatusMessage.loginNeeded(
              title: 'Log in to see your bookings',
              body: 'Your upcoming and past stays appear here.',
              onLogIn: widget.onLogIn,
            ),
          ],
        ),
      );
    }

    final bookings = _bookings;
    final upcoming = [
      ...?bookings?.where((b) => b.status == BookingStatus.upcoming),
    ]..sort((a, b) => a.checkIn.compareTo(b.checkIn));
    final past = [
      ...?bookings?.where((b) => b.status != BookingStatus.upcoming),
    ]..sort((a, b) => b.checkIn.compareTo(a.checkIn));

    Widget tab(List<Booking> list, StatusMessage empty) {
      final Widget content;
      if (_error case final error? when bookings == null) {
        content = StatusMessage.loadFailed(
          'your bookings',
          error,
          onRetry: _retry,
        );
      } else if (bookings == null) {
        content = const LoadingResults(count: 2, label: 'Loading bookings');
      } else if (list.isEmpty) {
        content = empty;
      } else {
        content = Column(
          spacing: 16,
          children: [
            for (final booking in list)
              BookingCard(
                booking: booking,
                onView: () => widget.onViewHotel(booking),
                onCancel:
                    widget.onPreviewCancel == null || widget.onCancel == null
                    ? null
                    : () => _cancel(booking),
                onReview:
                    widget.onLoadReview == null || widget.onWriteReview == null
                    ? null
                    : () => _review(booking),
              ),
          ],
        );
      }
      return PageColumn(
        onRefresh: _load,
        children: [
          if (widget.sampleData) ...[
            const Align(
              alignment: AlignmentDirectional.centerStart,
              child: SampleDataNotice(
                message: "Sample bookings: the backend isn't connected.",
              ),
            ),
            const SizedBox(height: 16),
          ],
          content,
        ],
      );
    }

    String label(String name, List<Booking> list) =>
        bookings == null || list.isEmpty ? name : '$name (${list.length})';

    return DefaultTabController(
      length: 2,
      child: AppPageScaffold(
        title: 'My bookings',
        route: AppRoutes.bookings,
        navigation: widget.navigation,
        bottom: TabBar(
          labelColor: context.colors.primary,
          unselectedLabelColor: context.colors.textMuted,
          indicatorColor: context.colors.primary,
          tabs: [
            Tab(text: label('Upcoming', upcoming)),
            Tab(text: label('Past', past)),
          ],
        ),
        body: TabBarView(
          children: [
            tab(
              upcoming,
              StatusMessage(
                icon: Icons.luggage_outlined,
                title: 'No upcoming trips',
                body: 'Stays you book will show up here.',
                actionLabel: 'Find hotels',
                onAction: widget.onFindHotels,
              ),
            ),
            tab(
              past,
              const StatusMessage(
                icon: Icons.history_rounded,
                title: 'No past stays yet',
                body: 'Completed and cancelled bookings will show up here.',
              ),
            ),
          ],
        ),
      ),
    );
  }
}
