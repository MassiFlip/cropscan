import 'package:cropscan/app.dart';
import 'package:cropscan/features/field_data/field_screen.dart';
import 'package:cropscan/features/field_data/field_store.dart';
import 'package:cropscan/features/scan/android_inference.dart';
import 'package:cropscan/features/scan/inference.dart';
import 'package:cropscan/features/scan/photo_source.dart';
import 'package:flutter/widgets.dart';

Future<void> main() async {
  const demo = bool.fromEnvironment('CROPSCAN_DEMO');
  const prototype = bool.fromEnvironment('CROPSCAN_PROTOTYPE');
  const fieldData = bool.fromEnvironment('CROPSCAN_FIELD_DATA');
  FieldStore? fieldStore;
  var resumeCapture = false;
  if (fieldData) {
    WidgetsFlutterBinding.ensureInitialized();
    fieldStore = await FieldStore.open();
    resumeCapture = await fieldStore.pendingCapture() != null;
  }
  final store = fieldStore;
  runApp(
    CropScanApp(
      photos: AndroidPhotoSource(),
      prototype: prototype,
      fieldCollection: store == null
          ? null
          : (_) => FieldScreen(
              photos: AndroidPhotoSource(maxDimension: null),
              store: store,
            ),
      resumeFieldCollection: resumeCapture,
      inference: demo && !prototype
          ? const DemoInferenceService()
          : const AndroidInferenceService(prototype: prototype),
    ),
  );
}
