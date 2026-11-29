import 'package:cropscan/features/scan/photo_source.dart';
import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import 'field_quality.dart';
import 'field_store.dart';

class FieldScreen extends StatefulWidget {
  const FieldScreen({super.key, required this.photos, required this.store});

  final PhotoSource photos;
  final FieldStore store;

  @override
  State<FieldScreen> createState() => _FieldScreenState();
}

class _FieldScreenState extends State<FieldScreen> {
  final _form = GlobalKey<FormState>();
  final _fields = {
    for (final key in [
      'parcel',
      'session',
      'origin',
      'variety',
      'location',
      'provenance',
      'authorization',
      'captured_at',
    ])
      key: TextEditingController(),
  };
  List<Map<String, dynamic>> _records = [];
  Uint8List? _photo;
  FieldQuality? _quality;
  String? _origin, _recordedAt, _proposal, _message;
  List<String> _issues = [];
  bool _busy = true;

  @override
  void initState() {
    super.initState();
    _perform(() async {
      _records = await widget.store.records();
      final pending = await widget.store.pendingCapture();
      if (pending != null) {
        try {
          await _inspect(
            await widget.photos.recover(),
            pending,
            recovered: true,
          );
        } finally {
          await widget.store.markCapture(null);
        }
      }
    });
  }

  @override
  void dispose() {
    for (final controller in _fields.values) {
      controller.dispose();
    }
    super.dispose();
  }

  Future<void> _perform(Future<void> Function() action) async {
    setState(() {
      _busy = true;
      _message = null;
    });
    try {
      await action();
    } on PhotoFailure catch (error) {
      _message = error.message;
    } on FormatException catch (error) {
      _message = error.message;
    } catch (_) {
      _message = 'No se pudo completar la operación local. Intenta de nuevo.';
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _pick(PhotoOrigin origin) => _perform(() async {
    await widget.store.markCapture(origin.name);
    try {
      await _inspect(await widget.photos.pick(origin), origin.name);
    } finally {
      await widget.store.markCapture(null);
    }
  });

  Future<void> _inspect(
    Uint8List? photo,
    String origin, {
    bool recovered = false,
  }) async {
    if (photo == null || !mounted) return;
    _photo = null;
    final quality = await inspectFieldPhoto(photo);
    final duplicates = await widget.store.duplicateIssues(quality);
    if (!mounted) return;
    _photo = photo;
    _quality = quality;
    _issues = [...quality.issues, ...duplicates];
    _origin = origin;
    _recordedAt = DateTime.now().toUtc().toIso8601String();
    _fields['captured_at']!.text = origin == 'camera' && !recovered
        ? _recordedAt!
        : '';
  }

  Future<void> _save() async {
    if (_form.currentState?.validate() != true) return;
    final captured = _fields['captured_at']!.text.trim();
    final metadata = <String, Object?>{
      for (final item in _fields.entries) item.key: item.value.text.trim(),
      'recorded_at': _recordedAt,
      'captured_at': captured.isEmpty
          ? null
          : DateTime.parse(captured).toUtc().toIso8601String(),
      'capture_method': _origin,
      'proposed_label': _proposal,
      'capture_status': 'pendiente_validacion',
    };
    await _perform(() async {
      await widget.store.save(
        bytes: _photo!,
        quality: _quality!,
        metadata: metadata,
      );
      _records = await widget.store.records();
      if (!mounted) return;
      _photo = null;
      _proposal = null;
      _message = 'Foto guardada en este dispositivo. Pendiente de validación.';
    });
  }

  Future<void> _review(Map<String, dynamic> record) async {
    final form = GlobalKey<FormState>();
    final previous = record['confirmation'] as Map<String, dynamic>?;
    var label = previous?['label'] as String?;
    var reviewer = previous?['reviewer'] as String? ?? '';
    var evidence = previous?['evidence'] as String? ?? '';
    final value = await showDialog<Map<String, Object>>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Registrar revisión especializada'),
        content: SingleChildScrollView(
          child: Form(
            key: form,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Text(
                  'Registra una revisión que ya realizó un especialista. Usa códigos internos y una referencia verificable.',
                ),
                DropdownButtonFormField<String>(
                  initialValue: label,
                  isExpanded: true,
                  decoration: const InputDecoration(
                    labelText: 'Etiqueta confirmada',
                  ),
                  items: _labelOptions,
                  onChanged: (value) => label = value,
                  validator: (value) => value == null
                      ? 'Selecciona la etiqueta confirmada.'
                      : null,
                ),
                TextFormField(
                  initialValue: reviewer,
                  decoration: const InputDecoration(
                    labelText: 'Código del especialista',
                  ),
                  onChanged: (value) => reviewer = value.trim(),
                  validator: _required,
                ),
                TextFormField(
                  initialValue: evidence,
                  decoration: const InputDecoration(
                    labelText: 'Referencia de revisión',
                  ),
                  onChanged: (value) => evidence = value.trim(),
                  validator: _required,
                ),
              ],
            ),
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Cancelar'),
          ),
          FilledButton(
            onPressed: () {
              if (form.currentState?.validate() != true) return;
              Navigator.pop(context, {
                'label': label!,
                'reviewer': reviewer,
                'evidence': evidence,
                'confirmed_at': DateTime.now().toUtc().toIso8601String(),
              });
            },
            child: const Text('Registrar revisión'),
          ),
        ],
      ),
    );
    if (!mounted || value == null) return;
    await _perform(() async {
      await widget.store.confirm(record, value);
      _records = await widget.store.records();
      _message = 'Revisión registrada. La admisión se comprueba al preparar el dataset.';
    });
  }

  static String? _required(String? value) =>
      value == null || value.trim().isEmpty ? 'Campo obligatorio.' : null;

  static List<DropdownMenuItem<String>> get _labelOptions => [
    for (final option in fieldLabels.entries)
      DropdownMenuItem(value: option.key, child: Text(option.value)),
  ];

  Widget _field(String key, String label, {bool optional = false}) => Padding(
    padding: const EdgeInsets.only(bottom: 8),
    child: TextFormField(
      controller: _fields[key],
      decoration: InputDecoration(labelText: label),
      validator: !optional
          ? _required
          : (value) {
              final input = value?.trim() ?? '';
              if (input.isEmpty) return null;
              if (!RegExp(r'(Z|[+-][0-9]{2}:[0-9]{2})$').hasMatch(input) ||
                  DateTime.tryParse(input) == null) {
                return 'Usa fecha ISO con zona horaria, por ejemplo 2026-11-29T09:30:00-05:00.';
              }
              return null;
            },
    ),
  );

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Registro de campo')),
    body: SafeArea(
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          const Text(
            'Guarda fotos originales y sus datos en este dispositivo. La revisión automática comprueba la calidad de la foto.',
          ),
          const SizedBox(height: 12),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              FilledButton.icon(
                onPressed: _busy ? null : () => _pick(PhotoOrigin.camera),
                icon: const Icon(Icons.camera_alt_outlined),
                label: Text(_photo == null ? 'Tomar foto' : 'Repetir foto'),
              ),
              OutlinedButton.icon(
                onPressed: _busy ? null : () => _pick(PhotoOrigin.gallery),
                icon: const Icon(Icons.photo_library_outlined),
                label: const Text('Importar de galería'),
              ),
            ],
          ),
          if (_busy) const LinearProgressIndicator(),
          if (_message case final message?)
            Padding(
              padding: const EdgeInsets.symmetric(vertical: 12),
              child: Semantics(liveRegion: true, child: Text(message)),
            ),
          if (_photo case final bytes?) ...[
            const SizedBox(height: 12),
            Image.memory(
              bytes,
              height: 175,
              fit: BoxFit.contain,
              cacheWidth: 640,
            ),
            Text('${_quality!.width} × ${_quality!.height} píxeles'),
            for (final issue in _issues) Text(FieldQuality.issueText[issue]!),
            if (_issues.isEmpty)
              Form(
                key: _form,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    _field('parcel', 'Código de parcela o unidad productiva'),
                    _field('session', 'Código de sesión'),
                    _field('origin', 'Código de árbol, fruto o muestra'),
                    _field('variety', 'Variedad de palta'),
                    _field('location', 'Ubicación de captura (provincia)'),
                    _field('provenance', 'Referencia de procedencia'),
                    _field(
                      'authorization',
                      'Referencia de autorización o pendiente',
                    ),
                    _field(
                      'captured_at',
                      'Fecha y hora de captura (ISO con zona)',
                      optional: true,
                    ),
                    DropdownButtonFormField<String>(
                      initialValue: _proposal,
                      isExpanded: true,
                      decoration: const InputDecoration(
                        labelText: 'Etiqueta propuesta (opcional)',
                      ),
                      items: _labelOptions,
                      onChanged: _busy ? null : (value) => _proposal = value,
                    ),
                    const SizedBox(height: 12),
                    FilledButton(
                      onPressed: _busy ? null : _save,
                      child: const Text('Guardar como pendiente'),
                    ),
                  ],
                ),
              ),
          ],
          const SizedBox(height: 20),
          Text(
            'Registros locales (${_records.length})',
            style: Theme.of(context).textTheme.titleMedium,
          ),
          for (final record in _records)
            ListTile(
              title: Text('${record['parcel']} · ${record['session']}'),
              subtitle: Text(
                'Propuesta: ${fieldLabels[record['proposed_label']] ?? 'Sin propuesta'}\n'
                'Revisión: ${fieldLabels[record['confirmation']?['label']] ?? 'Pendiente de validación'}',
              ),
              onTap: _busy ? null : () => _review(record),
              trailing: const Icon(
                Icons.rate_review_outlined,
                semanticLabel: 'Registrar revisión',
              ),
            ),
          if (_records.isNotEmpty)
            OutlinedButton.icon(
              onPressed: _busy
                  ? null
                  : () => _perform(() async {
                      if (await widget.store.export()) {
                        _message = 'Paquete privado guardado. Contiene originales y sus metadatos.';
                      }
                    }),
              icon: const Icon(Icons.save_alt),
              label: const Text('Exportar paquete privado'),
            ),
        ],
      ),
    ),
  );
}
