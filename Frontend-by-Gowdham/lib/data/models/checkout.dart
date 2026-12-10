/// The server's price for a stay (contract v0.5, section 1.1). Valid until
/// [expiresAt]; it holds nothing.
class Quote {
  const Quote({
    required this.id,
    required this.nights,
    required this.subtotal,
    required this.discount,
    required this.taxes,
    required this.total,
    required this.refundable,
    required this.expiresAt,
    this.offerCode,
    this.cancellationPolicy,
    this.roomNumber,
  });

  final String id;

  /// One room's price for each night, in rupees.
  final List<({DateTime date, int price})> nights;
  final int subtotal;
  final int discount;
  final int taxes;

  /// What the guest pays, in rupees.
  final int total;
  final String? offerCode;
  final bool refundable;
  final String? cancellationPolicy;
  final DateTime expiresAt;
  final String? roomNumber;

  factory Quote.fromJson(Map<String, dynamic> json) => Quote(
    id: json['id'] as String,
    nights: [
      for (final night in json['nights'] as List)
        (
          date: DateTime.parse(night['date'] as String),
          price: (night['price'] as num).toInt(),
        ),
    ],
    subtotal: (json['subtotal'] as num).toInt(),
    discount: (json['discount'] as num).toInt(),
    taxes: (json['taxes'] as num).toInt(),
    total: (json['total'] as num).toInt(),
    offerCode: json['offerCode'] as String?,
    refundable: json['refundable'] as bool,
    cancellationPolicy: json['cancellationPolicy'] as String?,
    expiresAt: DateTime.parse(json['expiresAt'] as String),
    roomNumber: json['roomNumber'] as String?,
  );
}

/// A booking as the checkout sees it (contract v0.5, section 1.2).
class BookedStay {
  const BookedStay({
    required this.id,
    required this.reference,
    required this.status,
    required this.total,
    this.payBy,
    this.roomNumber,
  });

  final String id;

  /// What the guest quotes to the hotel, such as TV-RMB3Y2.
  final String reference;

  /// `pendingPayment`, `upcoming`, `completed`, `cancelled` or `expired`.
  final String status;
  final int total;

  /// While `pendingPayment`: when the hold on the room ends.
  final DateTime? payBy;
  final String? roomNumber;

  bool get confirmed => status == 'upcoming' || status == 'completed';

  factory BookedStay.fromJson(Map<String, dynamic> json) {
    final room = json['room'] as Map<String, dynamic>?;
    final payBy = json['payBy'] as String?;
    return BookedStay(
      id: json['id'] as String,
      reference: json['reference'] as String,
      status: json['status'] as String,
      total: (json['totalPrice'] as num).toInt(),
      payBy: payBy == null ? null : DateTime.parse(payBy),
      roomNumber: room?['number'] as String?,
    );
  }
}

/// What cancelling would give back (contract v0.5, section 3.1).
class CancellationPreview {
  const CancellationPreview({
    required this.allowed,
    required this.refundAmount,
    required this.penalty,
    this.message,
  });

  final bool allowed;
  final int refundAmount;
  final int penalty;
  final String? message;

  factory CancellationPreview.fromJson(Map<String, dynamic> json) =>
      CancellationPreview(
        allowed: json['allowed'] as bool,
        refundAmount: (json['refundAmount'] as num).toInt(),
        penalty: (json['penalty'] as num).toInt(),
        message: json['message'] as String?,
      );
}

/// The guest's own review of a stay (contract v0.5, section 9.3).
class MyReview {
  const MyReview({
    required this.rating,
    required this.text,
    required this.hidden,
  });

  final int rating;
  final String text;
  final bool hidden;

  factory MyReview.fromJson(Map<String, dynamic> json) => MyReview(
    rating: (json['rating'] as num).toInt(),
    text: json['text'] as String? ?? '',
    hidden: json['hidden'] as bool? ?? false,
  );
}
