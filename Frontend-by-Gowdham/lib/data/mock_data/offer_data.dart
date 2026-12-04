import '../../core/constants/app_assets.dart';
import '../models/offer.dart';

/// Fictional sample offers. Replace with backend data later.
abstract final class OfferData {
  static const current = [
    Offer(
      code: 'EARLY20',
      benefit: '20% off',
      title: 'Early bird stays',
      terms: 'Book at least 30 days before check-in.',
      image: AppAssets.hotelGoa,
    ),
    Offer(
      code: 'STAY3',
      benefit: 'Third night free',
      title: 'Long weekend escape',
      terms: 'Stay three nights and pay for two.',
      image: AppAssets.hotelCoimbatore,
    ),
    Offer(
      code: 'FIRST1500',
      benefit: '₹1,500 off',
      title: 'Your first booking',
      terms: 'For new guests, on bookings above ₹6,000.',
      image: AppAssets.hotelBangalore,
    ),
    Offer(
      code: 'FAMILY',
      benefit: 'Free breakfast',
      title: 'Family getaway',
      terms: 'For three or more guests staying two nights or longer.',
      image: AppAssets.hotelChennai,
    ),
  ];
}
