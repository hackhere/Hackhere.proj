class Offer {
  const Offer({
    required this.code,
    required this.benefit,
    required this.title,
    required this.terms,
    required this.image,
  });

  /// Coupon code the guest enters when booking.
  final String code;

  /// What the guest gets, such as "20% off".
  final String benefit;
  final String title;

  /// Who or what the offer applies to.
  final String terms;

  /// Asset path or http(s) URL.
  final String image;

  /// Reads an Offer from the API (API_CONTRACT.md, 3.2).
  factory Offer.fromJson(Map<String, dynamic> json) => Offer(
    code: json['code'] as String,
    benefit: json['benefit'] as String,
    title: json['title'] as String,
    terms: json['terms'] as String,
    image: json['imageUrl'] as String,
  );
}
