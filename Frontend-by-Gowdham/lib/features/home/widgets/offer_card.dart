import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../../../app/theme.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/utils/responsive.dart';
import '../../../core/widgets/app_image.dart';
import '../../../core/widgets/custom_button.dart';
import '../../../core/widgets/hover_builder.dart';
import '../../../data/models/offer.dart';

/// Photo above the details on phones, beside them on wider screens.
class OfferCard extends StatelessWidget {
  const OfferCard({super.key, required this.offer, required this.onView});

  final Offer offer;
  final VoidCallback onView;

  @override
  Widget build(BuildContext context) {
    return HoverBuilder(
      builder: (context, hovered) {
        // Stack keeps the photo's own size out of the card's height.
        final photo = Stack(
          fit: StackFit.expand,
          children: [
            Positioned.fill(
              child: ClipRect(
                child: AnimatedScale(
                  scale: hovered ? 1.05 : 1,
                  duration: const Duration(milliseconds: 400),
                  curve: Curves.easeOut,
                  child: AppImage(offer.image),
                ),
              ),
            ),
          ],
        );
        final details = Expanded(
          child: _OfferDetails(offer: offer, onView: onView),
        );

        return AnimatedContainer(
          duration: const Duration(milliseconds: 220),
          decoration: BoxDecoration(
            color: context.colors.surface,
            borderRadius: BorderRadius.circular(AppTheme.radiusLarge),
            boxShadow: hovered ? AppTheme.raisedShadow : AppTheme.softShadow,
          ),
          clipBehavior: Clip.antiAlias,
          child: context.isMobile
              ? Column(
                  children: [
                    SizedBox(height: 170, width: double.infinity, child: photo),
                    details,
                  ],
                )
              : Row(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    SizedBox(
                      width: context.screenWidth >= Breakpoints.wide
                          ? 220
                          : 180,
                      child: photo,
                    ),
                    details,
                  ],
                ),
        );
      },
    );
  }
}

class _OfferDetails extends StatelessWidget {
  const _OfferDetails({required this.offer, required this.onView});

  final Offer offer;
  final VoidCallback onView;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Padding(
      padding: EdgeInsets.all(context.isMobile ? 18 : 24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            offer.benefit,
            style: text.headlineMedium?.copyWith(color: context.colors.primary),
          ),
          const SizedBox(height: 8),
          Text(offer.title, style: text.titleMedium),
          const SizedBox(height: 4),
          Text(
            offer.terms,
            style: text.bodySmall?.copyWith(color: context.colors.textMuted),
          ),
          const SizedBox(height: 18),
          const Spacer(),
          _CouponCode(offer.code),
          const SizedBox(height: 10),
          CustomButton(
            label: 'View Hotels',
            compact: true,
            expand: true,
            onPressed: onView,
          ),
        ],
      ),
    );
  }
}

/// Shows the code and copies it when tapped.
class _CouponCode extends StatelessWidget {
  const _CouponCode(this.code);

  final String code;

  Future<void> _copy(BuildContext context) async {
    final messenger = ScaffoldMessenger.of(context);
    var message = 'Code $code copied';
    try {
      await Clipboard.setData(ClipboardData(text: code));
    } on PlatformException {
      // Browsers block copying on pages not served over HTTPS.
      message = 'Could not copy. Your code is $code';
    }
    messenger
      ..hideCurrentSnackBar()
      ..showSnackBar(SnackBar(content: Text(message)));
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Tooltip(
      message: 'Copy code $code',
      child: Material(
        color: context.colors.tint,
        borderRadius: BorderRadius.circular(AppTheme.radiusSmall),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: () => _copy(context),
          child: Container(
            constraints: const BoxConstraints(minHeight: 44),
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
            child: Row(
              children: [
                Expanded(
                  child: Text(
                    code,
                    style: text.labelLarge?.copyWith(
                      color: context.colors.primary,
                      letterSpacing: 1,
                    ),
                  ),
                ),
                const SizedBox(width: 8),
                Icon(
                  Icons.copy_rounded,
                  size: 18,
                  color: context.colors.primary,
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
