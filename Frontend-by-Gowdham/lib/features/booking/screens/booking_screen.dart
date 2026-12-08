import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/utils/amenity_icons.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/utils/responsive.dart';
import '../../../core/widgets/custom_button.dart';
import '../../../core/widgets/sample_data_notice.dart';
import '../../../data/models/app_user.dart';
import '../../../data/models/booking_request.dart';
import '../../../data/models/hotel_details.dart';
import '../../../data/models/hotel_search_query.dart';
import '../../auth/utils/account_input.dart';
import '../../hotel_details/widgets/details_section.dart';
import '../../select_room/widgets/stay_bar.dart';

/// The last step before payment: the stay, who is staying, the price and
/// the cancellation policy. Payment isn't built yet, so it ends at
/// "Continue to payment".
class BookingScreen extends StatefulWidget {
  const BookingScreen({
    super.key,
    required this.hotelId,
    required this.hotelName,
    required this.destination,
    required this.room,
    this.floor,
    this.roomNumber,
    required this.onPrice,
    required this.onLogIn,
    required this.onContinue,
    this.query,
    this.user,
    this.needsLogin = false,
    this.sampleData = false,
  });

  final String hotelId;
  final String hotelName;

  /// For the date picker's search, which needs a destination.
  final String destination;

  /// The room type, priced for [query] when it was given.
  final HotelRoom room;

  /// The room picked on the floor plan. Null for both when the hotel
  /// assigns the room.
  final int? floor;
  final String? roomNumber;
  final HotelSearchQuery? query;

  /// The room type priced for other dates, rooms or guests.
  final Future<HotelRoom> Function(HotelSearchQuery query) onPrice;

  /// Fills in the guest's details.
  final AppUser? user;

  /// True with a backend and nobody logged in: booking needs an account.
  final bool needsLogin;
  final VoidCallback onLogIn;
  final ValueChanged<BookingRequest> onContinue;
  final bool sampleData;

  @override
  State<BookingScreen> createState() => _BookingScreenState();
}

class _BookingScreenState extends State<BookingScreen> {
  final _form = GlobalKey<FormState>();
  late final _name = TextEditingController(text: widget.user?.fullName);
  late final _email = TextEditingController(text: widget.user?.email);
  late final _phone = TextEditingController(text: widget.user?.phone);
  final _requests = TextEditingController();

  late HotelSearchQuery? _query = widget.query;

  /// The room priced for [_query]. Starts as the room passed in.
  late Future<HotelRoom>? _priced = widget.query == null
      ? null
      : Future.value(widget.room);

  static const maxRequests = 300;

  @override
  void didUpdateWidget(BookingScreen old) {
    super.didUpdateWidget(old);
    // Logging in from this page fills in whatever is still empty.
    final user = widget.user;
    if (old.user == null && user != null) {
      for (final (field, value) in [
        (_name, user.fullName),
        (_email, user.email),
        (_phone, user.phone),
      ]) {
        if (field.text.trim().isEmpty) field.text = value;
      }
    }
  }

  @override
  void dispose() {
    for (final field in [_name, _email, _phone, _requests]) {
      field.dispose();
    }
    super.dispose();
  }

  void _changeStay(HotelSearchQuery query) {
    setState(() {
      _query = query;
      _priced = widget.onPrice(query);
    });
  }

  void _continue(HotelRoom room, HotelSearchQuery query) {
    if (!(_form.currentState?.validate() ?? false)) return;
    widget.onContinue(
      BookingRequest(
        hotelId: widget.hotelId,
        hotelName: widget.hotelName,
        roomId: room.id,
        roomName: room.name,
        floor: widget.floor,
        roomNumber: widget.roomNumber,
        checkIn: query.checkIn,
        checkOut: query.checkOut,
        rooms: query.rooms,
        guests: query.guests,
        estimatedTotal: _total(room, query),
        guest: GuestDetails(
          fullName: _name.text.trim(),
          email: _email.text.trim(),
          phone: _phone.text,
          specialRequests: _requests.text.trim(),
        ),
      ),
    );
  }

  static int _total(HotelRoom room, HotelSearchQuery query) =>
      room.pricePerNight * query.nights * query.rooms;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Scaffold(
      backgroundColor: context.colors.mist,
      appBar: AppBar(
        backgroundColor: context.colors.surface,
        surfaceTintColor: Colors.transparent,
        title: Text('Review and book', style: text.titleMedium),
      ),
      body: SingleChildScrollView(
        padding: EdgeInsets.fromLTRB(context.gutter, 16, context.gutter, 40),
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 720),
            child: FutureBuilder(
              future: _priced,
              builder: (context, snapshot) => _content(context, snapshot),
            ),
          ),
        ),
      ),
    );
  }

  Widget _content(BuildContext context, AsyncSnapshot<HotelRoom> priced) {
    final text = Theme.of(context).textTheme;
    final muted = text.bodyMedium?.copyWith(color: context.colors.textMuted);
    final query = _query;
    final loading = priced.connectionState == ConnectionState.waiting;
    // Until a new price arrives, the room passed in describes the room.
    final room = priced.data ?? widget.room;
    const gap = SizedBox(height: 28);

    return Form(
      key: _form,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (widget.sampleData) ...[
            const SampleDataNotice(),
            const SizedBox(height: 12),
          ],
          DetailsPanel(
            padding: const EdgeInsets.all(20),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(widget.hotelName, style: text.titleLarge),
                const SizedBox(height: 4),
                Text(
                  widget.roomNumber == null
                      ? '${room.name} · the hotel assigns the room'
                      : '${room.name} · Room ${widget.roomNumber}, '
                            'floor ${widget.floor}',
                  style: text.bodyLarge,
                ),
                Text(
                  '${room.beds} · up to '
                  '${Formatters.count(room.maxGuests, 'guest')} per room',
                  style: muted,
                ),
                const SizedBox(height: 16),
                StayBar(
                  query: query,
                  destination: widget.destination,
                  onChanged: _changeStay,
                ),
                if (query != null &&
                    query.rooms > 1 &&
                    widget.roomNumber != null) ...[
                  const SizedBox(height: 10),
                  Text(
                    'You picked room ${widget.roomNumber}. The hotel '
                    'assigns the other ${query.rooms - 1 == 1 ? 'room' : 'rooms'}'
                    ' of the same type.',
                    style: muted,
                  ),
                ],
              ],
            ),
          ),
          gap,
          DetailsSection(
            title: "Who's staying",
            subtitle: 'The hotel uses these details to contact you.',
            child: DetailsPanel(
              padding: const EdgeInsets.all(20),
              child: _GuestFields(
                name: _name,
                email: _email,
                phone: _phone,
                requests: _requests,
              ),
            ),
          ),
          gap,
          DetailsSection(
            title: 'Cancellation and extras',
            child: DetailsPanel(
              padding: const EdgeInsets.all(20),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Icon(
                        room.refundable
                            ? Icons.event_available_rounded
                            : Icons.money_off_rounded,
                        color: context.colors.primary,
                      ),
                      const SizedBox(width: 10),
                      Expanded(
                        child: Text(
                          room.cancellationPolicy ??
                              (room.refundable
                                  ? 'Refundable.'
                                  : 'Non-refundable.'),
                          style: text.bodyMedium,
                        ),
                      ),
                    ],
                  ),
                  if (room.inclusions.isNotEmpty) ...[
                    const SizedBox(height: 14),
                    Wrap(
                      spacing: 16,
                      runSpacing: 8,
                      children: [
                        for (final inclusion in room.inclusions)
                          Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              Icon(
                                inclusion.icon,
                                size: 18,
                                color: context.colors.primary,
                              ),
                              const SizedBox(width: 6),
                              Flexible(child: Text(inclusion.label)),
                            ],
                          ),
                      ],
                    ),
                  ],
                ],
              ),
            ),
          ),
          gap,
          DetailsSection(
            title: 'Price',
            child: _PriceAndPay(
              room: room,
              query: query,
              loading: loading,
              failed: priced.hasError,
              needsLogin: widget.needsLogin,
              onRetry: query == null ? null : () => _changeStay(query),
              onLogIn: widget.onLogIn,
              onContinue: query == null ? null : () => _continue(room, query),
            ),
          ),
        ],
      ),
    );
  }
}

class _GuestFields extends StatelessWidget {
  const _GuestFields({
    required this.name,
    required this.email,
    required this.phone,
    required this.requests,
  });

  final TextEditingController name;
  final TextEditingController email;
  final TextEditingController phone;
  final TextEditingController requests;

  static String? _validateName(String? input) {
    final value = input?.trim() ?? '';
    if (value.isEmpty) return "Enter the guest's full name";
    if (value.length < 2) return 'Enter a full name';
    return null;
  }

  @override
  Widget build(BuildContext context) {
    const gap = SizedBox(height: 14);
    return AutofillGroup(
      child: Column(
        children: [
          TextFormField(
            controller: name,
            validator: _validateName,
            keyboardType: TextInputType.name,
            textCapitalization: TextCapitalization.words,
            textInputAction: TextInputAction.next,
            autofillHints: const [AutofillHints.name],
            decoration: const InputDecoration(
              labelText: 'Full name',
              prefixIcon: Icon(Icons.badge_outlined),
            ),
          ),
          gap,
          TextFormField(
            controller: email,
            validator: AccountInput.validateEmail,
            keyboardType: TextInputType.emailAddress,
            textInputAction: TextInputAction.next,
            autofillHints: const [AutofillHints.email],
            autocorrect: false,
            decoration: const InputDecoration(
              labelText: 'Email address',
              prefixIcon: Icon(Icons.mail_outline_rounded),
            ),
          ),
          gap,
          TextFormField(
            controller: phone,
            validator: AccountInput.validatePhone,
            keyboardType: TextInputType.phone,
            textInputAction: TextInputAction.next,
            autofillHints: const [AutofillHints.telephoneNumberNational],
            inputFormatters: [
              FilteringTextInputFormatter.digitsOnly,
              LengthLimitingTextInputFormatter(10),
            ],
            decoration: const InputDecoration(
              labelText: 'Phone number',
              prefixIcon: Icon(Icons.phone_outlined),
              prefixText: '+91 ',
            ),
          ),
          gap,
          TextFormField(
            controller: requests,
            maxLines: 3,
            maxLength: _BookingScreenState.maxRequests,
            textCapitalization: TextCapitalization.sentences,
            decoration: const InputDecoration(
              labelText: 'Special requests (optional)',
              hintText: 'Such as a late arrival or a high floor',
              alignLabelWithHint: true,
            ),
          ),
        ],
      ),
    );
  }
}

class _PriceAndPay extends StatelessWidget {
  const _PriceAndPay({
    required this.room,
    required this.query,
    required this.loading,
    required this.failed,
    required this.needsLogin,
    required this.onRetry,
    required this.onLogIn,
    required this.onContinue,
  });

  final HotelRoom room;
  final HotelSearchQuery? query;
  final bool loading;
  final bool failed;
  final bool needsLogin;
  final VoidCallback? onRetry;
  final VoidCallback onLogIn;
  final VoidCallback? onContinue;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final muted = text.bodyMedium?.copyWith(color: context.colors.textMuted);
    final query = this.query;

    final Widget body;
    if (query == null) {
      body = Text('Add your dates to see the price.', style: muted);
    } else if (loading) {
      body = const Padding(
        padding: EdgeInsets.symmetric(vertical: 12),
        child: Center(child: CircularProgressIndicator()),
      );
    } else if (failed) {
      body = Row(
        children: [
          Icon(Icons.error_outline_rounded, color: context.colors.error),
          const SizedBox(width: 8),
          Expanded(
            child: Text(
              "We couldn't get the price for these dates.",
              style: text.bodyMedium,
            ),
          ),
          TextButton(onPressed: onRetry, child: const Text('Try again')),
        ],
      );
    } else {
      final total = _BookingScreenState._total(room, query);
      body = Column(
        children: [
          _Line(
            '${Formatters.inr(room.pricePerNight)} × '
            '${Formatters.count(query.nights, 'night')}'
            '${query.rooms > 1 ? ' × ${query.rooms} rooms' : ''}',
            Formatters.inr(total),
          ),
          const Divider(height: 24),
          _Line('Estimated total', Formatters.inr(total), strong: true),
          const SizedBox(height: 8),
          Text(
            'The nightly price is the average over your stay. The exact '
            'total is confirmed before you pay.',
            style: text.bodySmall?.copyWith(color: context.colors.textMuted),
          ),
        ],
      );
    }

    final reason = switch (room.availability) {
      RoomAvailability.soldOut =>
        'This room type is sold out for these dates. Try other dates.',
      RoomAvailability.tooSmall =>
        'This room type is too small for ${query?.guests} guests. Add a room '
            'or pick another type.',
      RoomAvailability.unknown => "This room can't be booked right now.",
      _ => null,
    };
    final ready = query != null && !loading && !failed && reason == null;

    return DetailsPanel(
      padding: const EdgeInsets.all(20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          body,
          if (reason != null && query != null && !loading) ...[
            const SizedBox(height: 12),
            Text(
              reason,
              style: text.bodyMedium?.copyWith(color: context.colors.error),
            ),
          ],
          const SizedBox(height: 20),
          if (needsLogin) ...[
            CustomButton(
              label: 'Log in to book',
              icon: Icons.login_rounded,
              expand: true,
              onPressed: onLogIn,
            ),
            const SizedBox(height: 8),
            Text(
              "You'll come back here with your details kept.",
              style: muted,
              textAlign: TextAlign.center,
            ),
          ] else ...[
            CustomButton(
              label: 'Continue to payment',
              icon: Icons.lock_outline_rounded,
              expand: true,
              onPressed: ready ? onContinue : null,
            ),
            const SizedBox(height: 8),
            Text(
              'Your room is held once payment starts.',
              style: muted,
              textAlign: TextAlign.center,
            ),
          ],
        ],
      ),
    );
  }
}

class _Line extends StatelessWidget {
  const _Line(this.label, this.amount, {this.strong = false});

  final String label;
  final String amount;
  final bool strong;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final style = strong ? text.titleMedium : text.bodyMedium;
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Expanded(child: Text(label, style: style)),
        const SizedBox(width: 12),
        Text(amount, style: style),
      ],
    );
  }
}
