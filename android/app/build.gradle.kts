import java.util.Base64

plugins {
    id("com.android.application")
    id("dev.flutter.flutter-gradle-plugin")
}

val dartDefines = providers.gradleProperty("dart-defines").orNull
    ?.split(",")
    ?.map { String(Base64.getDecoder().decode(it), Charsets.UTF_8) }
    .orEmpty()
val prototype = "CROPSCAN_PROTOTYPE=true" in dartDefines
val experimental = "CROPSCAN_EXPERIMENTAL=true" in dartDefines
val fieldData = "CROPSCAN_FIELD_DATA=true" in dartDefines
val fusion = "CROPSCAN_FUSION_C10=true" in dartDefines
val fusionDir = if (fusion) {
    val target = providers.gradleProperty("target").orNull.orEmpty().replace('\\', '/')
    require(target == "lib/main_fusion.dart" || target.endsWith("/lib/main_fusion.dart")) {
        "CROPSCAN_FUSION_C10 requires --target lib/main_fusion.dart"
    }
    require(!prototype && !experimental && !fieldData && "CROPSCAN_DEMO=true" !in dartDefines)
    file(providers.environmentVariable("CROPSCAN_FUSION_ASSETS").get())
} else null
require(!fieldData || (!prototype && !experimental)) {
    "Build the field data variant separately."
}
require(!experimental || (!prototype && "CROPSCAN_DEMO=true" !in dartDefines)) {
    "Build CropScan Experimental separately from the prototype and demo."
}
if (experimental) {
    val target = providers.gradleProperty("target").orNull.orEmpty().replace('\\', '/')
    require(target == "lib/main_experimental.dart" || target.endsWith("/lib/main_experimental.dart")) {
        "CROPSCAN_EXPERIMENTAL requires --target lib/main_experimental.dart"
    }
}

abstract class PreparePrototypeAssets : DefaultTask() {
    @get:InputFile abstract val modelFile: RegularFileProperty
    @get:OutputDirectory abstract val outputDirectory: DirectoryProperty

    @TaskAction
    fun prepare() {
        val model = modelFile.get().asFile
        model.copyTo(outputDirectory.get().asFile.resolve(model.name), overwrite = true)
    }
}

android {
    namespace = "pe.edu.cropscan"
    compileSdk = flutter.compileSdkVersion
    ndkVersion = flutter.ndkVersion

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    defaultConfig {
        applicationId = when {
            fusion -> "pe.edu.cropscan.fusion"
            fieldData -> "pe.edu.cropscan.field"
            experimental -> "pe.edu.cropscan.experimental"
            prototype -> "pe.edu.cropscan.prototype"
            else -> "pe.edu.cropscan"
        }
        manifestPlaceholders["appLabel"] = when {
            fusion -> "CropScan Fusión C10"
            fieldData -> "CropScan Campo"
            experimental -> "CropScan Experimental"
            prototype -> "CropScan Prototipo"
            else -> "CropScan"
        }
        manifestPlaceholders["cropscanActivity"] = if (fusion) ".FusionActivity" else ".MainActivity"
        minSdk = 29
        targetSdk = flutter.targetSdkVersion
        versionCode = flutter.versionCode
        versionName = flutter.versionName
    }

    if (fusion) {
        sourceSets.getByName("main").java.srcDir("src/fusion/java")
        sourceSets.getByName("release").manifest.srcFile("src/fusion/AndroidManifest.xml")
        packaging.jniLibs.excludes.addAll(listOf("**/armeabi-v7a/**", "**/x86/**"))
    }

    buildTypes {
        release {
            // Local demo artifact. Configure a private signing key for publication.
            signingConfig = signingConfigs.getByName("debug")
        }
    }
}

if (prototype) {
    androidComponents.onVariants { variant ->
        val suffix = variant.name.replaceFirstChar { it.uppercaseChar() }
        val prepareAssets = tasks.register<PreparePrototypeAssets>("prepare${suffix}PrototypeAssets") {
            modelFile.set(rootProject.layout.projectDirectory.file("../model/prototype/crop-visual-prototype.tflite"))
            outputDirectory.set(layout.buildDirectory.dir("generated/prototypeAssets/${variant.name}"))
        }
        variant.sources.assets?.addGeneratedSourceDirectory(prepareAssets, PreparePrototypeAssets::outputDirectory)
    }
}

if (experimental) {
    androidComponents.onVariants { variant ->
        val suffix = variant.name.replaceFirstChar { it.uppercaseChar() }
        val prepareAssets = tasks.register<PreparePrototypeAssets>("prepare${suffix}ExperimentalAssets") {
            modelFile.set(rootProject.layout.projectDirectory.file(
                "../model/experiments/cnn_900_run_01/cropscan_experimental.tflite"
            ))
            outputDirectory.set(layout.buildDirectory.dir("generated/experimentalAssets/${variant.name}"))
        }
        variant.sources.assets?.addGeneratedSourceDirectory(prepareAssets, PreparePrototypeAssets::outputDirectory)
    }
}

if (fusionDir != null) {
    val assetNames = listOf("fusion-mobile.tflite", "fusion-dino.onnx", "fusion-head.json")
    require(assetNames.all { fusionDir.resolve(it).isFile }) { "Missing exported C10 model assets" }
    androidComponents.onVariants { variant ->
        val suffix = variant.name.replaceFirstChar { it.uppercaseChar() }
        for ((index, name) in assetNames.withIndex()) {
            val task = tasks.register<PreparePrototypeAssets>("prepare${suffix}FusionAsset$index") {
                modelFile.set(fusionDir.resolve(name))
                outputDirectory.set(layout.buildDirectory.dir("generated/fusionAssets/${variant.name}/$index"))
            }
            variant.sources.assets?.addGeneratedSourceDirectory(task, PreparePrototypeAssets::outputDirectory)
        }
    }
}

dependencies {
    implementation("com.google.ai.edge.litert:litert:1.4.0")
    if (fusion) implementation("com.microsoft.onnxruntime:onnxruntime-android:1.32.0")
}

kotlin {
    compilerOptions {
        jvmTarget = org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17
    }
}

flutter {
    source = "../.."
}
