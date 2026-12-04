import '../../core/constants/app_assets.dart';
import '../models/booking.dart';

/// Fictional bookings for previewing My bookings. Dates are relative to
/// today, so there is always one upcoming and two past stays.
abstract final class SampleBookings {
  static List<Booking> all() {
    final today = DateTime.now();
    DateTime day(int offset) =>
        DateTime(today.year, today.month, today.day + offset);
    return [
      Booking(
        id: 'bk-1',
        reference: 'TV-48213',
        hotelId: 'goa-1',
        hotelName: 'Palmera Cliff Resort',
        area: 'Vagator',
        city: 'Goa',
        image: AppAssets.hotelGoa,
        checkIn: day(16),
        checkOut: day(19),
        rooms: 1,
        guests: 2,
        totalPrice: 34500,
        status: BookingStatus.upcoming,
      ),
      Booking(
        id: 'bk-2',
        reference: 'TV-47105',
        hotelId: 'maa-1',
        hotelName: 'Coral House',
        area: 'East Coast Road',
        city: 'Chennai',
        image: AppAssets.hotelChennai,
        checkIn: day(-45),
        checkOut: day(-43),
        rooms: 1,
        guests: 2,
        totalPrice: 14400,
        status: BookingStatus.completed,
      ),
      Booking(
        id: 'bk-3',
        reference: 'TV-46380',
        hotelId: 'blr-1',
        hotelName: 'Courtyard Terraces',
        area: 'Indiranagar',
        city: 'Bangalore',
        image: AppAssets.hotelBangalore,
        checkIn: day(-110),
        checkOut: day(-108),
        rooms: 2,
        guests: 4,
        totalPrice: 25600,
        status: BookingStatus.cancelled,
      ),
    ];
  }
}
