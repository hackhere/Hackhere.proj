import '../../core/constants/app_assets.dart';
import '../models/hotel.dart';

/// Fictional sample hotels. Replace with backend data later.
abstract final class HotelData {
  static const coimbatore = Hotel(
    id: 'cbe-1',
    name: 'Nilgiri Palm Retreat',
    area: 'Avinashi Road',
    city: 'Coimbatore',
    rating: 4.6,
    reviewCount: 842,
    pricePerNight: 4800,
    amenities: [HotelAmenity.pool, HotelAmenity.wifi, HotelAmenity.breakfast],
    image: AppAssets.hotelCoimbatore,
  );
  static const chennai = Hotel(
    id: 'maa-1',
    name: 'Coral House',
    area: 'East Coast Road',
    city: 'Chennai',
    rating: 4.7,
    reviewCount: 1268,
    pricePerNight: 7200,
    amenities: [HotelAmenity.beachAccess, HotelAmenity.pool, HotelAmenity.spa],
    image: AppAssets.hotelChennai,
  );
  static const bangalore = Hotel(
    id: 'blr-1',
    name: 'Courtyard Terraces',
    area: 'Indiranagar',
    city: 'Bangalore',
    rating: 4.5,
    reviewCount: 1034,
    pricePerNight: 6400,
    amenities: [HotelAmenity.wifi, HotelAmenity.gym, HotelAmenity.parking],
    image: AppAssets.hotelBangalore,
  );
  static const goa = Hotel(
    id: 'goi-1',
    name: 'Palmera Cliff Resort',
    area: 'Vagator',
    city: 'Goa',
    rating: 4.8,
    reviewCount: 2310,
    pricePerNight: 11500,
    amenities: [HotelAmenity.beachAccess, HotelAmenity.pool, HotelAmenity.spa],
    image: AppAssets.hotelGoa,
  );

  static const featured = [coimbatore, chennai, bangalore, goa];

  /// Suggestions for the destination field.
  static const destinations = [
    'Bangalore',
    'Chennai',
    'Coimbatore',
    'Goa',
    'Hyderabad',
    'Jaipur',
    'Kochi',
    'Mumbai',
    'Munnar',
    'Ooty',
    'Puducherry',
  ];
}
