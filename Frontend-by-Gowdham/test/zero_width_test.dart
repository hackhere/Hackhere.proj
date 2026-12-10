import 'package:flutter_test/flutter_test.dart';
import 'package:hotel_booking/features/ai_chat/widgets/chat_empty_state.dart';
import 'package:hotel_booking/features/home/widgets/discover_sections.dart';
import 'package:material_ui/material_ui.dart';

import 'test_app.dart';

/// Android lays the first frame out at width 0, before the window has its
/// size. A negative width there breaks the whole page for good.
void main() {
  for (final (name, section) in [
    ('features grid', ExploreFeaturesSection(onExplore: () {})),
    ('chat skills', ChatEmptyState(prompts: const [], onPrompt: (_) {})),
  ]) {
    testWidgets('the $name lays out at width 0', (tester) async {
      await tester.pumpWidget(
        testApp(
          Align(
            alignment: Alignment.topLeft,
            child: SizedBox(
              width: 0,
              child: SingleChildScrollView(child: section),
            ),
          ),
        ),
      );
      final error = tester.takeException();
      expect(
        error.toString(),
        isNot(contains('negative')),
        reason: 'a width below zero',
      );
    });
  }
}
