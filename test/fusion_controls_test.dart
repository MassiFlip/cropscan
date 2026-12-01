import 'package:cropscan/features/scan/photo_source.dart';
import 'package:cropscan/main_fusion.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test(
    'uses the maximum of two distinct references and holds out their hashes',
    () {
      final controls = FusionControls();
      controls.add((hash: 'a', score: -1.0));
      expect(
        () => controls.possibleScale((hash: 'probe', score: 0.0)),
        throwsA(isA<PhotoFailure>()),
      );
      expect(
        () => controls.add((hash: 'a', score: 0.0)),
        throwsA(isA<PhotoFailure>()),
      );
      controls.add((hash: 'b', score: 0.125));
      expect(
        () => controls.possibleScale((hash: 'b', score: 0.125)),
        throwsA(isA<PhotoFailure>()),
      );
      expect(controls.possibleScale((hash: 'probe', score: 0.125)), isFalse);
      expect(controls.possibleScale((hash: 'probe', score: 0.126)), isTrue);
      controls.clear();
      expect(controls.ready, isFalse);
    },
  );
}
