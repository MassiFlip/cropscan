import 'dart:ui' as ui;
import 'dart:typed_data';

import 'package:crypto/crypto.dart';

class FieldQuality {
  const FieldQuality({
    required this.sha256,
    required this.extension,
    required this.width,
    required this.height,
    required this.brightness,
    required this.sharpness,
    required this.visualHash,
  });

  final String sha256, extension, visualHash;
  final int width, height;
  final double brightness, sharpness;

  List<String> get issues => [
    if (width < 480 || height < 480 || (width < 640 && height < 640))
      'resolucion',
    if (brightness < 45) 'oscura',
    if (brightness > 215) 'sobreexpuesta',
    if (sharpness < 22) 'borrosa',
  ];

  Map<String, Object> toJson() => {
    'width': width,
    'height': height,
    'brightness': brightness,
    'sharpness': sharpness,
    'dhash': visualHash,
    'issues': issues,
  };

  static const issueText = {
    'resolucion': 'Resolución insuficiente',
    'oscura': 'Iluminación demasiado baja',
    'sobreexpuesta': 'Iluminación demasiado alta',
    'borrosa': 'Poco detalle, posible desenfoque',
    'duplicada': 'Esta foto ya está registrada',
    'similar': 'Foto muy similar a otra captura',
  };
}

int visualDistance(String first, String second) {
  var difference = 0;
  for (var index = 0; index < 16; index++) {
    var bits =
        int.parse(first[index], radix: 16) ^
        int.parse(second[index], radix: 16);
    while (bits != 0) {
      bits &= bits - 1;
      difference++;
    }
  }
  return difference;
}

Future<FieldQuality> inspectFieldPhoto(Uint8List bytes) async {
  final extension = switch (bytes) {
    [0xff, 0xd8, 0xff, ...] => 'jpg',
    [137, 80, 78, 71, 13, 10, 26, 10, ...] => 'png',
    _ => throw const FormatException('Selecciona una foto JPEG o PNG válida.'),
  };
  final buffer = await ui.ImmutableBuffer.fromUint8List(bytes);
  ui.ImageDescriptor? descriptor;
  ui.Codec? codec;
  ui.Image? image;
  try {
    descriptor = await ui.ImageDescriptor.encoded(buffer);
    if (descriptor.width * descriptor.height > 40000000) {
      throw const FormatException('La foto excede los 40 megapíxeles.');
    }
    codec = await descriptor.instantiateCodec(
      targetWidth: 64,
      targetHeight: 64,
    );
    if (codec.frameCount != 1) {
      throw const FormatException('Usa una fotografía sin animación.');
    }
    image = (await codec.getNextFrame()).image;
    final rgba = (await image.toByteData(format: ui.ImageByteFormat.rawRgba))!;
    final gray = List<double>.generate(4096, (i) {
      final start = i * 4;
      return (299 * rgba.getUint8(start) +
              587 * rgba.getUint8(start + 1) +
              114 * rgba.getUint8(start + 2)) /
          1000;
    });
    var sum = 0.0;
    var squares = 0.0;
    for (var y = 1; y < 63; y++) {
      for (var x = 1; x < 63; x++) {
        final i = y * 64 + x;
        final edge =
            4 * gray[i] -
            gray[i - 1] -
            gray[i + 1] -
            gray[i - 64] -
            gray[i + 64];
        sum += edge;
        squares += edge * edge;
      }
    }
    final hash = StringBuffer();
    for (var y = 0; y < 8; y++) {
      var row = 0;
      for (var x = 0; x < 8; x++) {
        final i = (y * 8 + 4) * 64 + x * 7 + 4;
        row = (row << 1) | (gray[i] > gray[i + 7] ? 1 : 0);
      }
      hash.write(row.toRadixString(16).padLeft(2, '0'));
    }
    return FieldQuality(
      sha256: sha256.convert(bytes).toString(),
      extension: extension,
      width: descriptor.width,
      height: descriptor.height,
      brightness: gray.reduce((a, b) => a + b) / gray.length,
      sharpness: squares / 3844 - (sum / 3844) * (sum / 3844),
      visualHash: hash.toString(),
    );
  } on FormatException {
    rethrow;
  } catch (_) {
    throw const FormatException(
      'La fotografía está dañada o el formato no es válido.',
    );
  } finally {
    image?.dispose();
    codec?.dispose();
    descriptor?.dispose();
    buffer.dispose();
  }
}
