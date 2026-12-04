import '../../core/api/api_client.dart';
import '../mock_data/destination_data.dart';
import '../mock_data/offer_data.dart';
import '../models/offer.dart';

/// Homepage content: offers and destination suggestions.
/// Without a backend ([api] null) it returns the sample data.
class ContentRepository {
  const ContentRepository(this.api);

  final ApiClient? api;

  Future<List<Offer>> offers() async {
    final api = this.api;
    if (api == null) return OfferData.current;
    final json = await api.get('/v1/offers');
    return readJson(
      () => [
        for (final offer in json['offers'] as List)
          Offer.fromJson(offer as Map<String, dynamic>),
      ],
    );
  }

  Future<List<String>> destinations() async {
    final api = this.api;
    if (api == null) return DestinationData.all;
    final json = await api.get('/v1/destinations');
    return readJson(() => List<String>.from(json['destinations'] as List));
  }
}
