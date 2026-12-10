import 'package:latlong2/latlong.dart';

import '../../core/constants/app_assets.dart';
import '../models/hotel.dart';
import '../models/hotel_search_query.dart';

/// Fictional hotels for previewing the search page, and a search that runs on
/// the device. The real search belongs to the backend.
abstract final class SampleHotels {
  static const all = [
    Hotel(
      id: 'cbe-1',
      name: 'Nilgiri Palm Retreat',
      area: 'Avinashi Road',
      city: 'Coimbatore',
      rating: 4.6,
      reviewCount: 842,
      pricePerNight: 4800,
      amenities: [
        HotelAmenity.pool,
        HotelAmenity.wifi,
        HotelAmenity.breakfast,
        HotelAmenity.parking,
      ],
      image: AppAssets.hotelCoimbatore,
      location: LatLng(11.029, 77.008),
    ),
    Hotel(
      id: 'maa-1',
      name: 'Coral House',
      area: 'East Coast Road',
      city: 'Chennai',
      rating: 4.7,
      reviewCount: 1268,
      pricePerNight: 7200,
      amenities: [
        HotelAmenity.beachAccess,
        HotelAmenity.pool,
        HotelAmenity.spa,
        HotelAmenity.wifi,
      ],
      image: AppAssets.hotelChennai,
      location: LatLng(12.905, 80.25),
    ),
    Hotel(
      id: 'blr-1',
      name: 'Courtyard Terraces',
      area: 'Indiranagar',
      city: 'Bangalore',
      rating: 4.5,
      reviewCount: 1034,
      pricePerNight: 6400,
      amenities: [
        HotelAmenity.wifi,
        HotelAmenity.gym,
        HotelAmenity.parking,
        HotelAmenity.breakfast,
      ],
      image: AppAssets.hotelBangalore,
      location: LatLng(12.9719, 77.6412),
    ),
    Hotel(
      id: 'goi-1',
      name: 'Palmera Cliff Resort',
      area: 'Vagator',
      city: 'Goa',
      rating: 4.8,
      reviewCount: 2310,
      pricePerNight: 11500,
      amenities: [
        HotelAmenity.beachAccess,
        HotelAmenity.pool,
        HotelAmenity.spa,
        HotelAmenity.breakfast,
      ],
      image: AppAssets.hotelGoa,
      location: LatLng(15.599, 73.744),
    ),
    Hotel(
      id: 'goi-2',
      name: 'Sandbar Bay Cottages',
      area: 'Palolem',
      city: 'Goa',
      rating: 4.3,
      reviewCount: 618,
      pricePerNight: 3900,
      amenities: [
        HotelAmenity.beachAccess,
        HotelAmenity.wifi,
        HotelAmenity.breakfast,
      ],
      image: AppAssets.heroBackground,
      location: LatLng(15.01, 74.023),
    ),
    Hotel(
      id: 'maa-2',
      name: 'Marina Lights Hotel',
      area: 'Besant Nagar',
      city: 'Chennai',
      rating: 4.2,
      reviewCount: 954,
      pricePerNight: 5200,
      amenities: [
        HotelAmenity.wifi,
        HotelAmenity.gym,
        HotelAmenity.breakfast,
        HotelAmenity.parking,
      ],
      image: AppAssets.hotelBangalore,
      location: LatLng(13.0003, 80.2667),
    ),
    Hotel(
      id: 'cbe-2',
      name: 'Lakeview Residency',
      area: 'Race Course',
      city: 'Coimbatore',
      rating: 4.1,
      reviewCount: 431,
      pricePerNight: 3200,
      amenities: [
        HotelAmenity.wifi,
        HotelAmenity.parking,
        HotelAmenity.breakfast,
      ],
      image: AppAssets.hotelChennai,
      location: LatLng(11.0, 76.974),
    ),
    Hotel(
      id: 'blr-2',
      name: 'Garden Court Suites',
      area: 'Koramangala',
      city: 'Bangalore',
      rating: 4.4,
      reviewCount: 1580,
      pricePerNight: 5600,
      amenities: [HotelAmenity.wifi, HotelAmenity.gym, HotelAmenity.pool],
      image: AppAssets.hotelCoimbatore,
      location: LatLng(12.9352, 77.6245),
    ),
  ];

  /// Waits a moment, as a network request would, then filters and sorts [all].
  static Future<List<Hotel>> search(HotelSearchQuery query) async {
    await Future<void>.delayed(const Duration(milliseconds: 700));
    final place = query.destination.trim().toLowerCase();
    final filters = query.filters;
    final results = all.where((hotel) {
      final matchesPlace =
          place.isEmpty ||
          [
            hotel.city,
            hotel.area,
            hotel.name,
          ].any((text) => text.toLowerCase().contains(place));
      return matchesPlace &&
          (filters.maxPrice == null ||
              hotel.pricePerNight <= filters.maxPrice!) &&
          (filters.minRating == null || hotel.rating >= filters.minRating!) &&
          filters.amenities.every(hotel.amenities.contains);
    }).toList();
    switch (query.sort) {
      case HotelSort.recommended:
        // Weighs rating by how many people rated.
        results.sort(
          (a, b) => (b.rating * 1000 + b.reviewCount / 10).compareTo(
            a.rating * 1000 + a.reviewCount / 10,
          ),
        );
      case HotelSort.priceLow:
        results.sort((a, b) => a.pricePerNight.compareTo(b.pricePerNight));
      case HotelSort.priceHigh:
        results.sort((a, b) => b.pricePerNight.compareTo(a.pricePerNight));
      case HotelSort.rating:
        results.sort((a, b) => b.rating.compareTo(a.rating));
    }
    return results;
  }
}
