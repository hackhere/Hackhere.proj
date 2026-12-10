import 'package:material_ui/material_ui.dart';

import '../../../core/api/api_exception.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/utils/formatters.dart';
import '../../../data/models/booking.dart';
import '../../../data/models/checkout.dart';

String _failure(Object error, String fallback) {
  if (error is! ApiException) return fallback;
  return switch (error.code) {
    ApiException.network ||
    ApiException.timeout => 'Check your connection and try again.',
    _ when error.message.isNotEmpty => error.message,
    _ => fallback,
  };
}

/// Shows the refund first, then cancels. True when the booking was cancelled.
Future<bool> confirmCancellation(
  BuildContext context, {
  required Booking booking,
  required Future<CancellationPreview> Function(String id) onPreview,
  required Future<void> Function(String id) onCancel,
}) async {
  final cancelled = await showDialog<bool>(
    context: context,
    builder: (_) => _CancelDialog(
      booking: booking,
      onPreview: onPreview,
      onCancel: onCancel,
    ),
  );
  return cancelled ?? false;
}

class _CancelDialog extends StatefulWidget {
  const _CancelDialog({
    required this.booking,
    required this.onPreview,
    required this.onCancel,
  });

  final Booking booking;
  final Future<CancellationPreview> Function(String id) onPreview;
  final Future<void> Function(String id) onCancel;

  @override
  State<_CancelDialog> createState() => _CancelDialogState();
}

class _CancelDialogState extends State<_CancelDialog> {
  late final Future<CancellationPreview> _preview = widget.onPreview(
    widget.booking.id,
  );
  bool _busy = false;
  String? _error;

  Future<void> _cancel() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await widget.onCancel(widget.booking.id);
      if (mounted) Navigator.of(context).pop(true);
    } catch (error) {
      if (mounted) {
        setState(() {
          _busy = false;
          _error = _failure(error, "We couldn't cancel it. Try again.");
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return AlertDialog(
      title: Text('Cancel ${widget.booking.reference}?'),
      content: FutureBuilder(
        future: _preview,
        builder: (context, snapshot) {
          if (snapshot.connectionState != ConnectionState.done) {
            return const SizedBox(
              height: 80,
              child: Center(child: CircularProgressIndicator()),
            );
          }
          final preview = snapshot.data;
          if (preview == null) {
            return Text(
              _failure(
                snapshot.error ?? '',
                "We couldn't check the refund. Try again.",
              ),
            );
          }
          return Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                '${widget.booking.hotelName}, '
                '${Formatters.date(widget.booking.checkIn)} – '
                '${Formatters.date(widget.booking.checkOut)}',
                style: text.bodyMedium,
              ),
              const SizedBox(height: 12),
              if (!preview.allowed)
                Text(
                  preview.message ?? "This booking can't be cancelled.",
                  style: text.bodyMedium,
                )
              else ...[
                Text(
                  'Refund: ${Formatters.inr(preview.refundAmount)}',
                  style: text.titleMedium,
                ),
                if (preview.penalty > 0)
                  Text(
                    'Cancellation charge: ${Formatters.inr(preview.penalty)}',
                    style: text.bodyMedium,
                  ),
                if (preview.message != null) ...[
                  const SizedBox(height: 6),
                  Text(
                    preview.message!,
                    style: text.bodySmall?.copyWith(
                      color: context.colors.textMuted,
                    ),
                  ),
                ],
              ],
              if (_error != null) ...[
                const SizedBox(height: 12),
                Text(
                  _error!,
                  style: text.bodyMedium?.copyWith(color: context.colors.error),
                ),
              ],
            ],
          );
        },
      ),
      actions: [
        TextButton(
          onPressed: _busy ? null : () => Navigator.of(context).pop(false),
          child: const Text('Keep booking'),
        ),
        FutureBuilder(
          future: _preview,
          builder: (context, snapshot) => FilledButton(
            onPressed: snapshot.data?.allowed == true && !_busy
                ? _cancel
                : null,
            style: FilledButton.styleFrom(
              backgroundColor: context.colors.error,
            ),
            child: Text(_busy ? 'Cancelling…' : 'Cancel booking'),
          ),
        ),
      ],
    );
  }
}

/// Reviewing a past stay. True when a review was sent.
Future<bool> writeReview(
  BuildContext context, {
  required Booking booking,
  required Future<MyReview?> Function(String id) onLoad,
  required Future<void> Function(String id, int rating, String text) onSend,
}) async {
  final sent = await showDialog<bool>(
    context: context,
    builder: (_) =>
        _ReviewDialog(booking: booking, onLoad: onLoad, onSend: onSend),
  );
  return sent ?? false;
}

class _ReviewDialog extends StatefulWidget {
  const _ReviewDialog({
    required this.booking,
    required this.onLoad,
    required this.onSend,
  });

  final Booking booking;
  final Future<MyReview?> Function(String id) onLoad;
  final Future<void> Function(String id, int rating, String text) onSend;

  @override
  State<_ReviewDialog> createState() => _ReviewDialogState();
}

class _ReviewDialogState extends State<_ReviewDialog> {
  late final Future<MyReview?> _existing = widget.onLoad(widget.booking.id);
  final _text = TextEditingController();
  int _rating = 0;
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _text.dispose();
    super.dispose();
  }

  Future<void> _send() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await widget.onSend(widget.booking.id, _rating, _text.text);
      if (mounted) Navigator.of(context).pop(true);
    } catch (error) {
      if (mounted) {
        setState(() {
          _busy = false;
          _error = _failure(error, "We couldn't send your review. Try again.");
        });
      }
    }
  }

  Widget _stars(int rating, {bool editable = false}) => Row(
    mainAxisSize: MainAxisSize.min,
    children: [
      for (var star = 1; star <= 5; star++)
        IconButton(
          onPressed: editable && !_busy
              ? () => setState(() => _rating = star)
              : null,
          tooltip: editable ? '$star of 5' : null,
          icon: Icon(
            star <= rating ? Icons.star_rounded : Icons.star_border_rounded,
            color: Colors.amber.shade700,
            size: 32,
          ),
        ),
    ],
  );

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return FutureBuilder(
      future: _existing,
      builder: (context, snapshot) {
        final done = snapshot.connectionState == ConnectionState.done;
        final existing = snapshot.data;
        final Widget content;
        if (!done) {
          content = const SizedBox(
            height: 80,
            child: Center(child: CircularProgressIndicator()),
          );
        } else if (existing != null) {
          content = Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              _stars(existing.rating),
              if (existing.text.isNotEmpty) Text(existing.text),
              const SizedBox(height: 8),
              Text(
                existing.hidden
                    ? 'Your review was hidden by our team.'
                    : 'Thanks: your review is on the hotel’s page.',
                style: text.bodySmall?.copyWith(
                  color: context.colors.textMuted,
                ),
              ),
            ],
          );
        } else {
          content = Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text('How was your stay?', style: text.bodyMedium),
              _stars(_rating, editable: true),
              const SizedBox(height: 8),
              TextField(
                controller: _text,
                enabled: !_busy,
                maxLines: 4,
                maxLength: 2000,
                textCapitalization: TextCapitalization.sentences,
                decoration: const InputDecoration(
                  labelText: 'Tell other guests (optional)',
                  alignLabelWithHint: true,
                ),
              ),
              if (_error != null)
                Text(
                  _error!,
                  style: text.bodyMedium?.copyWith(color: context.colors.error),
                ),
            ],
          );
        }
        return AlertDialog(
          title: Text(widget.booking.hotelName),
          content: SingleChildScrollView(child: content),
          actions: [
            TextButton(
              onPressed: _busy ? null : () => Navigator.of(context).pop(false),
              child: Text(existing != null ? 'Close' : 'Not now'),
            ),
            if (done && existing == null)
              FilledButton(
                onPressed: _rating > 0 && !_busy ? _send : null,
                child: Text(_busy ? 'Sending…' : 'Send review'),
              ),
          ],
        );
      },
    );
  }
}
