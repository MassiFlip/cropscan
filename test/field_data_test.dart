import 'dart:io';
import 'dart:ui' as ui;

import 'package:cropscan/features/field_data/field_quality.dart';
import 'package:cropscan/features/field_data/field_screen.dart';
import 'package:cropscan/features/field_data/field_store.dart';
import 'package:cropscan/features/scan/photo_source.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

Future<Uint8List> _png(
  int width,
  int height, {
  bool textured = false,
  int gray = 20,
}) async {
  final recorder = ui.PictureRecorder();
  final canvas = ui.Canvas(recorder);
  final paint = ui.Paint()..color = ui.Color.fromARGB(255, gray, gray, gray);
  canvas.drawRect(
    ui.Rect.fromLTWH(0, 0, width.toDouble(), height.toDouble()),
    paint,
  );
  if (textured) {
    for (var row = 0; row < 24; row++) {
      for (var col = 0; col < 32; col++) {
        final value = (row + col).isEven ? 65 : 190;
        paint.color = ui.Color.fromARGB(255, value, value, value);
        canvas.drawRect(ui.Rect.fromLTWH(col * 20, row * 20, 20, 20), paint);
      }
    }
  }
  final picture = recorder.endRecording();
  final image = await picture.toImage(width, height);
  final data = (await image.toByteData(format: ui.ImageByteFormat.png))!;
  image.dispose();
  picture.dispose();
  return data.buffer.asUint8List(data.offsetInBytes, data.lengthInBytes);
}

class _EmptyStore extends FieldStore {
  _EmptyStore() : super(Directory('unused'));

  @override
  Future<List<Map<String, dynamic>>> records() async => [];

  @override
  Future<String?> pendingCapture() async => null;

  @override
  Future<void> markCapture(String? origin) async {}
}

class _PhotoSource implements PhotoSource {
  final calls = <PhotoOrigin>[];

  @override
  Future<Uint8List?> pick(PhotoOrigin origin) async {
    calls.add(origin);
    if (origin == PhotoOrigin.gallery) return Uint8List.fromList([1, 2, 3]);
    return null;
  }

  @override
  Future<Uint8List?> recover() async => null;
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test('detecta formato, resolución, iluminación y desenfoque', () async {
    await expectLater(inspectFieldPhoto(Uint8List(4)), throwsFormatException);
    final dark = await inspectFieldPhoto(await _png(200, 200));
    expect(dark.issues, ['resolucion', 'oscura', 'borrosa']);
    final bright = await inspectFieldPhoto(await _png(640, 480, gray: 251));
    expect(bright.issues, ['sobreexpuesta', 'borrosa']);
    final valid = await inspectFieldPhoto(await _png(640, 480, textured: true));
    expect(valid.issues, isEmpty);
    expect(visualDistance(valid.visualHash, valid.visualHash), 0);
  });

  test(
    'conserva bytes y metadatos, detecta copias y separa la revisión',
    () async {
      final root = await Directory.systemTemp.createTemp('cropscan-field-test');
      addTearDown(() => root.delete(recursive: true));
      final store = FieldStore(root);
      final bytes = await _png(640, 480, textured: true);
      final quality = await inspectFieldPhoto(bytes);
      await store.markCapture('camera');
      expect(await FieldStore(root).pendingCapture(), 'camera');
      await store.markCapture(null);
      await store.save(
        bytes: bytes,
        quality: quality,
        metadata: {
          'parcel': 'UP-01',
          'session': 'SES-01',
          'proposed_label': 'no_visible_signs',
          'recorded_at': '2026-11-29T12:00:00Z',
        },
      );
      final reopened = FieldStore(root);
      final record = (await reopened.records()).single;
      expect(record['parcel'], 'UP-01');
      expect(record['confirmation'], isNull);
      expect(await reopened.duplicateIssues(quality), ['duplicada']);
      final similar = FieldQuality(
        sha256: List.filled(64, '0').join(),
        extension: 'png',
        width: quality.width,
        height: quality.height,
        brightness: quality.brightness,
        sharpness: quality.sharpness,
        visualHash: quality.visualHash,
      );
      expect(await reopened.duplicateIssues(similar), ['similar']);
      await reopened.confirm(record, {
        'label': 'possible_scale',
        'reviewer': 'TST-AG-1',
        'evidence': 'synthetic-fixture',
      });
      final reviewed = (await FieldStore(root).records()).single;
      expect(reviewed['proposed_label'], 'no_visible_signs');
      expect(reviewed['confirmation']['label'], 'possible_scale');
      final stored = await File(
        '${root.path}/records/${quality.sha256}/photo.png',
      ).readAsBytes();
      expect(stored, bytes);
    },
  );

  testWidgets('permite repetir una captura cancelada o un formato inválido', (
    tester,
  ) async {
    final source = _PhotoSource();
    await tester.pumpWidget(
      MaterialApp(
        home: FieldScreen(photos: source, store: _EmptyStore()),
      ),
    );
    await tester.pumpAndSettle();
    await tester.tap(find.text('Tomar foto'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Importar de galería'));
    await tester.pumpAndSettle();
    expect(find.text('Selecciona una foto JPEG o PNG válida.'), findsOneWidget);
    expect(find.text('Guardar como pendiente'), findsNothing);
    await tester.tap(find.text('Tomar foto'));
    await tester.pumpAndSettle();
    expect(source.calls, [
      PhotoOrigin.camera,
      PhotoOrigin.gallery,
      PhotoOrigin.camera,
    ]);
  });
}
