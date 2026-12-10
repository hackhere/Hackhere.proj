import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/api/api_exception.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/utils/responsive.dart';
import '../../../core/widgets/custom_button.dart';
import '../../../data/models/booking_request.dart';
import '../../../data/models/checkout.dart';
import '../../../data/repositories/checkout_repository.dart';
import '../../hotel_details/widgets/details_section.dart';

/// Checkout: the server's exact price for the stay, then Book, which holds
/// the room, then payment.
///
/// Payment isn't built yet. Its place holds a placeholder: one button that
/// confirms the booking without taking money (the backend's mock provider),
/// so the stay shows up in My bookings.
class CheckoutScreen extends StatefulWidget {
  const CheckoutScreen({
    super.key,
    required this.request,
    required this.onQuote,
    required this.onBook,
    required this.onConfirm,
    required this.onMyBookings,
    required this.onHome,
  });

  final BookingRequest request;
  final Future<Quote> Function(BookingRequest request, String? offerCode)
  onQuote;
  final Future<BookedStay> Function(String quoteId, String idempotencyKey)
  onBook;
  final Future<BookedStay> Function(String bookingId) onConfirm;
  final VoidCallback onMyBookings;
  final VoidCallback onHome;

  @override
  State<CheckoutScreen> createState() => _CheckoutScreenState();
}

class _CheckoutScreenState extends State<CheckoutScreen> {
  final _offer = TextEditingController();

  Quote? _quote;
  bool _quoting = true;
  Object? _quoteError;
  String? _offerError;

  /// Made once per quote, so retrying Book after a timeout never books twice.
  String _key = CheckoutRepository.newIdempotencyKey();
  BookedStay? _booking;
  bool _holding = false;
  Object? _bookError;

  BookedStay? _confirmed;
  bool _confirming = false;
  Object? _confirmError;

  @override
  void initState() {
    super.initState();
    _getQuote();
  }

  @override
  void dispose() {
    _offer.dispose();
    super.dispose();
  }

  Future<void> _getQuote({String? offerCode}) async {
    setState(() {
      _quoting = true;
      _quoteError = null;
      _offerError = null;
      _bookError = null;
    });
    try {
      final quote = await widget.onQuote(widget.request, offerCode);
      if (!mounted) return;
      setState(() {
        _quote = quote;
        _key = CheckoutRepository.newIdempotencyKey();
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        // A code that doesn't apply keeps the last price and says why.
        if (error is ApiException && error.code == 'offer_not_applicable') {
          _offerError = error.message.isEmpty
              ? "This code can't be used here."
              : error.message;
        } else {
          _quoteError = error;
        }
      });
    } finally {
      if (mounted) setState(() => _quoting = false);
    }
  }

  void _applyOffer() {
    FocusScope.of(context).unfocus();
    _getQuote(offerCode: _offer.text);
  }

  void _removeOffer() {
    _offer.clear();
    _getQuote();
  }

  Future<void> _book() async {
    final quote = _quote;
    if (quote == null) return;
    setState(() {
      _holding = true;
      _bookError = null;
    });
    try {
      final booking = await widget.onBook(quote.id, _key);
      if (mounted) setState(() => _booking = booking);
    } catch (error) {
      if (mounted) setState(() => _bookError = error);
    } finally {
      if (mounted) setState(() => _holding = false);
    }
  }

  Future<void> _confirm() async {
    final booking = _booking;
    if (booking == null) return;
    setState(() {
      _confirming = true;
      _confirmError = null;
    });
    try {
      final confirmed = await widget.onConfirm(booking.id);
      if (mounted) setState(() => _confirmed = confirmed);
    } catch (error) {
      if (mounted) setState(() => _confirmError = error);
    } finally {
      if (mounted) setState(() => _confirming = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final confirmed = _confirmed;
    return PopScope(
      // Once booked, back would leave a held room behind: use the buttons.
      canPop: _booking == null || confirmed != null,
      child: Scaffold(
        backgroundColor: context.colors.mist,
        appBar: AppBar(
          backgroundColor: context.colors.surface,
          surfaceTintColor: Colors.transparent,
          automaticallyImplyLeading: _booking == null,
          title: Text(
            confirmed != null
                ? 'Booking confirmed'
                : _booking != null
                ? 'Payment'
                : 'Checkout',
            style: text.titleMedium,
          ),
        ),
        body: SingleChildScrollView(
          padding: EdgeInsets.fromLTRB(context.gutter, 16, context.gutter, 40),
          child: Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 720),
              child: confirmed != null
                  ? _Confirmed(
                      request: widget.request,
                      booking: confirmed,
                      onMyBookings: widget.onMyBookings,
                      onHome: widget.onHome,
                    )
                  : _checkout(context),
            ),
          ),
        ),
      ),
    );
  }

  Widget _checkout(BuildContext context) {
    final quote = _quote;
    final booking = _booking;
    const gap = SizedBox(height: 28);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _Summary(request: widget.request, quote: quote),
        gap,
        DetailsSection(
          title: 'Price',
          child: DetailsPanel(
            padding: const EdgeInsets.all(20),
            child: quote == null
                ? _quoting
                      ? const Padding(
                          padding: EdgeInsets.symmetric(vertical: 12),
                          child: Center(child: CircularProgressIndicator()),
                        )
                      : _Problem(
                          message: checkoutErrorMessage(_quoteError),
                          actionLabel: 'Try again',
                          onAction: () => _getQuote(offerCode: _offer.text),
                        )
                : _Price(
                    quote: quote,
                    rooms: widget.request.rooms,
                    offer: _offer,
                    offerError: _offerError,
                    busy: _quoting,
                    locked: booking != null,
                    onApply: _applyOffer,
                    onRemove: _removeOffer,
                  ),
          ),
        ),
        if (quote != null && _quoteError != null) ...[
          const SizedBox(height: 12),
          _Problem(
            message: checkoutErrorMessage(_quoteError),
            actionLabel: 'Try again',
            onAction: () => _getQuote(offerCode: _offer.text),
          ),
        ],
        gap,
        if (booking == null)
          _BookPanel(
            ready: quote != null && !_quoting && _quoteError == null,
            busy: _holding,
            error: _bookError,
            onBook: _book,
            onNewPrice: () => _getQuote(offerCode: _offer.text),
          )
        else
          _PaymentPlaceholder(
            booking: booking,
            busy: _confirming,
            error: _confirmError,
            onConfirm: _confirm,
            onLater: widget.onMyBookings,
          ),
      ],
    );
  }
}

/// What to tell the guest when a checkout request fails.
String checkoutErrorMessage(Object? error) {
  if (error is! ApiException) {
    return 'Something went wrong. Try again in a moment.';
  }
  return switch (error.code) {
    ApiException.notConnected =>
      "Booking isn't connected in this build of the app.",
    ApiException.network ||
    ApiException.timeout => 'Check your connection and try again.',
    'unauthorized' || 'login_required' => 'Log in again to book.',
    'sold_out' =>
      'This room just sold out for these dates. Go back and pick another '
          'room or dates.',
    'room_taken' =>
      'That room was just taken for these dates. Go back and pick another.',
    'quote_expired' => 'This price has expired. Get a new price to book.',
    'offer_unavailable' =>
      'The offer ran out a moment ago. Get a new price to book.',
    'payment_window_closed' =>
      'The hold on your room has ended. Start again from the room page.',
    'payments_unavailable' => "Payment isn't available in the app yet.",
    _ when error.message.isNotEmpty => error.message,
    _ when (error.status ?? 0) >= 500 =>
      'Something went wrong on our side. Try again in a moment.',
    _ => 'Something went wrong. Try again in a moment.',
  };
}

class _Summary extends StatelessWidget {
  const _Summary({required this.request, required this.quote});

  final BookingRequest request;
  final Quote? quote;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final muted = text.bodyMedium?.copyWith(color: context.colors.textMuted);
    final number = quote?.roomNumber ?? request.roomNumber;
    return DetailsPanel(
      padding: const EdgeInsets.all(20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(request.hotelName, style: text.titleLarge),
          const SizedBox(height: 4),
          Text(
            number == null
                ? '${request.roomName} · the hotel assigns the room'
                : '${request.roomName} · Room $number',
            style: text.bodyLarge,
          ),
          const SizedBox(height: 6),
          Text(
            '${Formatters.date(request.checkIn)} – '
            '${Formatters.date(request.checkOut)} · '
            '${Formatters.count(request.nights, 'night')} · '
            '${Formatters.count(request.rooms, 'room')} · '
            '${Formatters.count(request.guests, 'guest')}',
            style: muted,
          ),
          const SizedBox(height: 4),
          Text('Guest: ${request.guest.fullName}', style: muted),
        ],
      ),
    );
  }
}

class _Price extends StatelessWidget {
  const _Price({
    required this.quote,
    required this.rooms,
    required this.offer,
    required this.offerError,
    required this.busy,
    required this.locked,
    required this.onApply,
    required this.onRemove,
  });

  final Quote quote;
  final int rooms;
  final TextEditingController offer;
  final String? offerError;
  final bool busy;

  /// Booked: the price can't change any more.
  final bool locked;
  final VoidCallback onApply;
  final VoidCallback onRemove;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final muted = text.bodySmall?.copyWith(color: context.colors.textMuted);
    final perRoom = rooms > 1 ? ' × $rooms rooms' : '';
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (final night in quote.nights)
          _Line(
            '${Formatters.date(night.date)}$perRoom',
            Formatters.inr(night.price * rooms),
          ),
        const Divider(height: 24),
        _Line('Subtotal', Formatters.inr(quote.subtotal)),
        if (quote.discount > 0)
          _Line(
            'Offer ${quote.offerCode ?? ''}'.trim(),
            '− ${Formatters.inr(quote.discount)}',
            highlight: true,
          ),
        _Line('Taxes', Formatters.inr(quote.taxes)),
        const Divider(height: 24),
        _Line('Total', Formatters.inr(quote.total), strong: true),
        const SizedBox(height: 16),
        if (!locked) ...[
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(
                child: TextField(
                  controller: offer,
                  enabled: !busy,
                  textCapitalization: TextCapitalization.characters,
                  textInputAction: TextInputAction.done,
                  onSubmitted: (_) => onApply(),
                  decoration: InputDecoration(
                    labelText: 'Offer code',
                    prefixIcon: const Icon(Icons.local_offer_outlined),
                    errorText: offerError,
                    errorMaxLines: 2,
                  ),
                ),
              ),
              const SizedBox(width: 10),
              Padding(
                padding: const EdgeInsets.only(top: 6),
                child: quote.offerCode != null
                    ? TextButton(
                        onPressed: busy ? null : onRemove,
                        child: const Text('Remove'),
                      )
                    : CustomButton(
                        label: 'Apply',
                        compact: true,
                        loading: busy,
                        onPressed: busy ? null : onApply,
                      ),
              ),
            ],
          ),
          const SizedBox(height: 16),
        ],
        Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Icon(
              quote.refundable
                  ? Icons.event_available_rounded
                  : Icons.money_off_rounded,
              size: 20,
              color: context.colors.primary,
            ),
            const SizedBox(width: 8),
            Expanded(
              child: Text(
                quote.cancellationPolicy ??
                    (quote.refundable ? 'Refundable.' : 'Non-refundable.'),
                style: text.bodyMedium,
              ),
            ),
          ],
        ),
        if (!locked) ...[
          const SizedBox(height: 8),
          Text(
            'This price holds until '
            '${DateFormat('h:mm a').format(quote.expiresAt.toLocal())}.',
            style: muted,
          ),
        ],
      ],
    );
  }
}

class _BookPanel extends StatelessWidget {
  const _BookPanel({
    required this.ready,
    required this.busy,
    required this.error,
    required this.onBook,
    required this.onNewPrice,
  });

  final bool ready;
  final bool busy;
  final Object? error;
  final VoidCallback onBook;
  final VoidCallback onNewPrice;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final error = this.error;
    final expired =
        error is ApiException &&
        (error.code == 'quote_expired' || error.code == 'offer_unavailable');
    return DetailsPanel(
      padding: const EdgeInsets.all(20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (error != null) ...[
            _Problem(
              message: checkoutErrorMessage(error),
              actionLabel: expired ? 'Get a new price' : null,
              onAction: expired ? onNewPrice : null,
            ),
            const SizedBox(height: 16),
          ],
          CustomButton(
            label: 'Book and hold my room',
            icon: Icons.lock_outline_rounded,
            expand: true,
            loading: busy,
            onPressed: ready && !busy ? onBook : null,
          ),
          const SizedBox(height: 8),
          Text(
            'We hold your room for 15 minutes while you pay.',
            style: text.bodyMedium?.copyWith(color: context.colors.textMuted),
            textAlign: TextAlign.center,
          ),
        ],
      ),
    );
  }
}

/// Stands in for payment until it's built.
class _PaymentPlaceholder extends StatelessWidget {
  const _PaymentPlaceholder({
    required this.booking,
    required this.busy,
    required this.error,
    required this.onConfirm,
    required this.onLater,
  });

  final BookedStay booking;
  final bool busy;
  final Object? error;
  final VoidCallback onConfirm;
  final VoidCallback onLater;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final muted = text.bodyMedium?.copyWith(color: context.colors.textMuted);
    final payBy = booking.payBy;
    return DetailsSection(
      title: 'Payment',
      child: DetailsPanel(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                Icon(Icons.payments_outlined, color: context.colors.primary),
                const SizedBox(width: 10),
                Expanded(
                  child: Text(
                    'Online payment is coming soon',
                    style: text.titleMedium,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 10),
            Text(
              'Your room is held under booking ${booking.reference}'
              '${payBy == null ? '' : ' until ${DateFormat('h:mm a').format(payBy.toLocal())}'}'
              '. For now you can confirm it without paying: no money is '
              'taken.',
              style: muted,
            ),
            if (error != null) ...[
              const SizedBox(height: 14),
              _Problem(message: checkoutErrorMessage(error)),
            ],
            const SizedBox(height: 18),
            CustomButton(
              label: 'Confirm booking without paying',
              icon: Icons.check_circle_outline_rounded,
              expand: true,
              loading: busy,
              onPressed: busy ? null : onConfirm,
            ),
            const SizedBox(height: 8),
            TextButton(
              onPressed: busy ? null : onLater,
              child: const Text('Not now: go to My bookings'),
            ),
          ],
        ),
      ),
    );
  }
}

class _Confirmed extends StatelessWidget {
  const _Confirmed({
    required this.request,
    required this.booking,
    required this.onMyBookings,
    required this.onHome,
  });

  final BookingRequest request;
  final BookedStay booking;
  final VoidCallback onMyBookings;
  final VoidCallback onHome;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final muted = text.bodyMedium?.copyWith(color: context.colors.textMuted);
    final number = booking.roomNumber;
    return DetailsPanel(
      padding: const EdgeInsets.all(28),
      child: Column(
        children: [
          Icon(
            Icons.check_circle_rounded,
            size: 64,
            color: context.colors.primary,
          ),
          const SizedBox(height: 16),
          Text("You're booked!", style: text.headlineSmall),
          const SizedBox(height: 8),
          Text(
            'Booking ${booking.reference}',
            style: text.titleMedium,
            textAlign: TextAlign.center,
          ),
          const SizedBox(height: 16),
          Text(
            [
              request.hotelName,
              number == null
                  ? request.roomName
                  : 'Room $number, ${request.roomName}',
              '${Formatters.date(request.checkIn)} – '
                  '${Formatters.date(request.checkOut)}',
              '${Formatters.inr(booking.total)} total',
            ].join('\n'),
            style: muted,
            textAlign: TextAlign.center,
          ),
          const SizedBox(height: 8),
          Text(
            'Quote the booking number to the hotel when you arrive.',
            style: muted,
            textAlign: TextAlign.center,
          ),
          const SizedBox(height: 24),
          CustomButton(
            label: 'View my bookings',
            icon: Icons.luggage_outlined,
            expand: true,
            onPressed: onMyBookings,
          ),
          const SizedBox(height: 8),
          TextButton(onPressed: onHome, child: const Text('Back to home')),
        ],
      ),
    );
  }
}

class _Problem extends StatelessWidget {
  const _Problem({required this.message, this.actionLabel, this.onAction});

  final String message;
  final String? actionLabel;
  final VoidCallback? onAction;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final action = onAction;
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Icon(Icons.error_outline_rounded, color: context.colors.error),
        const SizedBox(width: 8),
        Expanded(child: Text(message, style: text.bodyMedium)),
        if (action != null && actionLabel != null)
          TextButton(onPressed: action, child: Text(actionLabel!)),
      ],
    );
  }
}

class _Line extends StatelessWidget {
  const _Line(
    this.label,
    this.amount, {
    this.strong = false,
    this.highlight = false,
  });

  final String label;
  final String amount;
  final bool strong;
  final bool highlight;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    var style = strong ? text.titleMedium : text.bodyMedium;
    if (highlight) style = style?.copyWith(color: context.colors.primary);
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 3),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Expanded(child: Text(label, style: style)),
          const SizedBox(width: 12),
          Text(amount, style: style),
        ],
      ),
    );
  }
}
