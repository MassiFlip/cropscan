import 'dart:convert';
import 'dart:io';

import 'package:flutter/services.dart';

import 'field_quality.dart';

const fieldLabels = {
  'no_visible_signs': 'Palta sana',
  'possible_scale': 'Palta con queresa',
};

class FieldStore {
  FieldStore(this.root);

  static const _channel = MethodChannel('pe.edu.cropscan/field_data');
  final Directory root;
  File get _pending => File('${root.path}/pending-capture');
  Directory get _records => Directory('${root.path}/records');

  static Future<FieldStore> open() async {
    final path = await _channel.invokeMethod<String>('directory');
    return FieldStore(Directory(path!));
  }

  Future<String?> pendingCapture() async =>
      await _pending.exists() ? await _pending.readAsString() : null;

  Future<void> markCapture(String? origin) async {
    await root.create(recursive: true);
    if (origin == null) {
      if (await _pending.exists()) await _pending.delete();
    } else {
      await _pending.writeAsString(origin, flush: true);
    }
  }

  Future<bool> export() async =>
      await _channel.invokeMethod<bool>('export') ?? false;

  Future<List<Map<String, dynamic>>> records() async {
    if (!await _records.exists()) return [];
    final found = <Map<String, dynamic>>[];
    await for (final dir in _records.list(followLinks: false)) {
      if (dir is! Directory ||
          !RegExp(r'^[a-f0-9]{64}$')
              .hasMatch(dir.uri.pathSegments.reversed.skip(1).first)) {
        continue;
      }
      final metadata = await File('${dir.path}/metadata.json').readAsString();
      found.add(jsonDecode(metadata) as Map<String, dynamic>);
    }
    return found..sort(
      (a, b) =>
          (b['recorded_at'] as String).compareTo(a['recorded_at'] as String),
    );
  }

  Future<List<String>> duplicateIssues(FieldQuality quality) async {
    final stored = await records();
    if (stored.any((entry) => entry['sha256'] == quality.sha256)) {
      return ['duplicada'];
    }
    if (stored.any(
      (entry) =>
          visualDistance(
            entry['quality']['dhash'] as String,
            quality.visualHash,
          ) <=
          4,
    )) {
      return ['similar'];
    }
    return [];
  }

  Future<void> save({
    required Uint8List bytes,
    required FieldQuality quality,
    required Map<String, Object?> metadata,
  }) async {
    await _records.create(recursive: true);
    final destination = Directory('${_records.path}/${quality.sha256}');
    final staging = await _records.createTemp('.pending-');
    try {
      if (await destination.exists()) {
        throw StateError('Esta foto ya está registrada.');
      }
      await File('${staging.path}/photo.${quality.extension}')
          .writeAsBytes(bytes, flush: true);
      await File('${staging.path}/metadata.json').writeAsString(
        jsonEncode({
          ...metadata,
          'schema': 1,
          'type': 'original',
          'sha256': quality.sha256,
          'photo': 'photo.${quality.extension}',
          'quality': quality.toJson(),
          'confirmation': null,
        }),
        flush: true,
      );
      await staging.rename(destination.path);
    } finally {
      if (await staging.exists()) await staging.delete(recursive: true);
    }
  }

  Future<void> confirm(
    Map<String, dynamic> record,
    Map<String, Object> confirmation,
  ) async {
    final folder = '${_records.path}/${record['sha256']}';
    final staged = File('$folder/.metadata.pending');
    await staged.writeAsString(
      jsonEncode({...record, 'confirmation': confirmation}),
      flush: true,
    );
    await staged.rename('$folder/metadata.json');
  }
}
