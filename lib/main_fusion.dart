import 'dart:math' as math;

import 'package:cropscan/features/scan/photo_source.dart';
import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

typedef FusionScore = ({String hash, double score});

class FusionControls {
  final _scores = <String, double>{};

  int get count => _scores.length;
  bool get ready => count >= 2;

  void add(FusionScore reference) {
    if (_scores.containsKey(reference.hash)) {
      throw const PhotoFailure('Esa referencia sana ya está registrada.');
    }
    _scores[reference.hash] = reference.score;
  }

  bool possibleScale(FusionScore candidate) {
    if (!ready) {
      throw const PhotoFailure('Agrega al menos dos referencias sanas.');
    }
    if (_scores.containsKey(candidate.hash)) {
      throw const PhotoFailure(
        'Usa una foto distinta de las referencias sanas.',
      );
    }
    return candidate.score > _scores.values.reduce(math.max);
  }

  void clear() => _scores.clear();
}

Future<FusionScore> _androidScore(Uint8List photo) async {
  const channel = MethodChannel('pe.edu.cropscan/fusion_c10');
  final returned = await channel.invokeMapMethod<String, Object>(
    'score',
    photo,
  );
  final hash = returned?['hash'];
  final score = returned?['score'];
  if (hash is! String || score is! double || !score.isFinite) {
    throw const FormatException('Invalid score payload');
  }
  return (hash: hash, score: score);
}

void main() {
  if (!const bool.fromEnvironment('CROPSCAN_FUSION_C10')) {
    throw StateError('Compila con --dart-define=CROPSCAN_FUSION_C10=true.');
  }
  runApp(
    MaterialApp(
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorSchemeSeed: const Color(0xFF32673B),
        useMaterial3: true,
      ),
      home: FusionScreen(source: AndroidPhotoSource(maxDimension: null)),
    ),
  );
}

class FusionScreen extends StatefulWidget {
  const FusionScreen({
    required this.source,
    this.scorer = _androidScore,
    super.key,
  });

  final PhotoSource source;
  final Future<FusionScore> Function(Uint8List) scorer;

  @override
  State<FusionScreen> createState() => _FusionScreenState();
}

class _FusionScreenState extends State<FusionScreen> {
  final _controls = FusionControls();
  bool _busy = false;
  bool _confirmed = false;
  String? _message;

  Future<void> _choose({
    required bool reference,
    required PhotoOrigin origin,
  }) async {
    setState(() {
      _busy = true;
      _message = null;
    });
    try {
      final photo = await widget.source.pick(origin);
      if (!mounted || photo == null) return;
      final value = await widget.scorer(photo);
      if (!mounted) return;
      if (reference) {
        _controls.add(value);
        setState(() => _message = 'Referencia guardada para esta sesión.');
      } else {
        final isPositive = _controls.possibleScale(value);
        setState(
          () => _message = isPositive
              ? 'Posible queresa · Puntaje ${value.score.toStringAsFixed(3)}'
              : 'Sin signos visibles · Puntaje ${value.score.toStringAsFixed(3)}',
        );
      }
    } on PhotoFailure catch (error) {
      if (mounted) setState(() => _message = error.message);
    } catch (_) {
      if (mounted) {
        setState(
          () => _message = 'No se pudo analizar. Usa un JPG o PNG opaco y vuelve a intentar.',
        );
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final enabled = !_busy && _confirmed;
    return Scaffold(
      appBar: AppBar(title: const Text('CropScan · Fusión C10')),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(20),
          children: [
            Text(
              'Variante experimental',
              style: Theme.of(context).textTheme.headlineSmall,
            ),
            const Text(
              'Calibración con fotos sanas de la misma procedencia. REQ-02 pendiente de validación en campo.',
            ),
            CheckboxListTile(
              contentPadding: EdgeInsets.zero,
              title: const Text(
                'Confirmo que las referencias son sanas y del mismo origen que la foto a evaluar.',
              ),
              value: _confirmed,
              onChanged: _busy
                  ? null
                  : (value) => setState(() {
                      _confirmed = value ?? false;
                      _controls.clear();
                      _message = null;
                    }),
            ),
            Text('Referencias sanas registradas: ${_controls.count}'),
            OutlinedButton.icon(
              onPressed: enabled
                  ? () => _choose(reference: true, origin: PhotoOrigin.gallery)
                  : null,
              icon: const Icon(Icons.add_photo_alternate_outlined),
              label: const Text('Agregar referencia sana'),
            ),
            FilledButton.icon(
              onPressed: enabled && _controls.ready
                  ? () => _choose(reference: false, origin: PhotoOrigin.gallery)
                  : null,
              icon: const Icon(Icons.photo_library_outlined),
              label: const Text('Evaluar desde galería'),
            ),
            OutlinedButton.icon(
              onPressed: enabled && _controls.ready
                  ? () => _choose(reference: false, origin: PhotoOrigin.camera)
                  : null,
              icon: const Icon(Icons.camera_alt_outlined),
              label: const Text('Evaluar con cámara'),
            ),
            TextButton(
              onPressed: _busy || _controls.count == 0
                  ? null
                  : () => setState(() {
                      _controls.clear();
                      _message = null;
                    }),
              child: const Text('Restablecer referencias'),
            ),
            if (_busy) const LinearProgressIndicator(),
            if (_message case final message?)
              Semantics(liveRegion: true, child: Text(message)),
          ],
        ),
      ),
    );
  }
}
