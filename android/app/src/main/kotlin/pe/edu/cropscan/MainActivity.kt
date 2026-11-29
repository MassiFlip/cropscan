package pe.edu.cropscan

import android.app.Activity
import android.content.Intent
import android.util.Log
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel
import io.flutter.plugin.common.StandardMethodCodec
import java.io.FileNotFoundException
import java.io.File
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

class MainActivity : FlutterActivity() {
    private val fieldExportRequest = 701
    private var inferenceChannel: MethodChannel? = null
    private var experimentalChannel: MethodChannel? = null
    private var fieldChannel: MethodChannel? = null
    private var fieldExport: MethodChannel.Result? = null
    private val fieldDirectory get() = File(filesDir, "field-data-v1")

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        val messenger = flutterEngine.dartExecutor.binaryMessenger
        if (packageName == "pe.edu.cropscan.field") {
            fieldChannel = MethodChannel(messenger, "pe.edu.cropscan/field_data").apply {
                setMethodCallHandler { call, result ->
                    when (call.method) {
                        "directory" -> result.success(fieldDirectory.absolutePath)
                        "export" -> chooseFieldExport(result)
                        else -> result.notImplemented()
                    }
                }
            }
        }
        if (applicationContext.packageName == "pe.edu.cropscan.experimental") {
            experimentalChannel = experimentalInferenceChannel(messenger, applicationContext.assets)
            return
        }
        val classifier = CropClassifier(applicationContext.assets)
        inferenceChannel = MethodChannel(
            messenger,
            "pe.edu.cropscan/inference",
            StandardMethodCodec.INSTANCE,
            messenger.makeBackgroundTaskQueue(),
        ).apply {
            setMethodCallHandler { call, result ->
                if (call.method != "analyze" && call.method != "analyzePrototype") {
                    result.notImplemented()
                    return@setMethodCallHandler
                }
                val photo = call.arguments as? ByteArray
                if (photo == null || photo.isEmpty()) {
                    result.error("invalid_photo", null, null)
                    return@setMethodCallHandler
                }
                try {
                    result.success(classifier.analyze(photo, prototype = call.method == "analyzePrototype"))
                } catch (_: FileNotFoundException) {
                    result.error("model_missing", null, null)
                } catch (error: Exception) {
                    Log.e("CropScan", "Local inference failed", error)
                    result.error("inference_failed", null, null)
                }
            }
        }
    }

    @Suppress("DEPRECATION")
    private fun chooseFieldExport(result: MethodChannel.Result) {
        if (fieldExport != null) {
            result.error("export_busy", null, null)
            return
        }
        val document = Intent(Intent.ACTION_CREATE_DOCUMENT).apply {
            addCategory(Intent.CATEGORY_OPENABLE)
            putExtra(Intent.EXTRA_LOCAL_ONLY, true)
            type = "application/zip"
            putExtra(Intent.EXTRA_TITLE, "CropScan-Campo-privado.zip")
        }
        fieldExport = result
        try {
            startActivityForResult(document, fieldExportRequest)
        } catch (_: Exception) {
            fieldExport = null
            result.error("no_document_picker", null, null)
        }
    }

    @Deprecated("Required by the current FlutterActivity result bridge.")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        if (requestCode != fieldExportRequest) {
            super.onActivityResult(requestCode, resultCode, data)
            return
        }
        val result = fieldExport ?: return
        val uri = data?.data
        if (resultCode != Activity.RESULT_OK || uri == null) {
            fieldExport = null
            result.success(false)
            return
        }
        Thread {
            val exported = runCatching {
                val output = contentResolver.openOutputStream(uri, "wt")
                    ?: throw FileNotFoundException("Export destination unavailable")
                ZipOutputStream(output).use { zip ->
                    val records = File(fieldDirectory, "records").listFiles().orEmpty()
                    for (record in records.sortedBy { it.name }) {
                        if (!record.isDirectory || !record.name.matches(Regex("[a-f0-9]{64}"))) continue
                        val metadata = File(record, "metadata.json")
                        check(metadata.isFile)
                        val photo = listOf(File(record, "photo.jpg"), File(record, "photo.png")).single { it.isFile }
                        for (file in listOf(metadata, photo)) {
                            zip.putNextEntry(ZipEntry("records/${record.name}/${file.name}"))
                            file.inputStream().use { it.copyTo(zip) }
                            zip.closeEntry()
                        }
                    }
                }
            }
            runOnUiThread {
                fieldExport = null
                if (exported.isSuccess) result.success(true)
                else result.error("export_failed", null, null)
            }
        }.start()
    }

    override fun cleanUpFlutterEngine(flutterEngine: FlutterEngine) {
        fieldChannel?.setMethodCallHandler(null)
        fieldChannel = null
        experimentalChannel?.setMethodCallHandler(null)
        experimentalChannel = null
        inferenceChannel?.setMethodCallHandler(null)
        inferenceChannel = null
        super.cleanUpFlutterEngine(flutterEngine)
    }
}
