"""Verify the production Java engine in a private Android instrumentation package."""

import argparse
import json
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path

import numpy as np

from fusion_c10 import control_split, digest, held_indices, load

PACKAGE = "pe.edu.cropscan.fusion.probe"
PROBE = """package pe.edu.cropscan;
import android.app.Instrumentation;
import android.os.Bundle;
import android.os.SystemClock;
import java.io.InputStream;
import java.util.Arrays;
import org.json.JSONArray;
public final class FusionProbe extends Instrumentation {
    @Override public void onCreate(Bundle args) { super.onCreate(args); start(); }
    @Override public void onStart() {
        Bundle result = new Bundle();
        try (FusionEngine engine = new FusionEngine(getContext())) {
            String[] files = getContext().getAssets().list("fixtures");
            Arrays.sort(files);
            JSONArray scores = new JSONArray();
            long start = SystemClock.elapsedRealtime();
            for (String name : files) {
                try (InputStream photo = getContext().getAssets().open("fixtures/" + name)) {
                    scores.put(engine.score(photo.readAllBytes()).get("score"));
                }
            }
            result.putString("scores", scores.toString());
            result.putLong("total_ms", SystemClock.elapsedRealtime() - start);
            finish(-1, result);
        } catch (Throwable error) {
            result.putString("error", error.toString());
            android.util.Log.e("CropScanFusionProbe", "Probe failed", error);
            finish(0, result);
        }
    }
}
"""


def execute(*arguments, timeout=90):
    result = subprocess.run([str(arg) for arg in arguments], check=True, capture_output=True,
                            text=True, encoding="utf-8", errors="replace", timeout=timeout)
    if result.stderr:
        print(result.stderr, file=sys.stderr, end="")
    return result.stdout.strip()


def build(args, work, rows, indices, abi):
    tools = args.sdk / "build-tools/36.0.0"
    platform = args.sdk / "platforms/android-36/android.jar"
    manifest = work / "AndroidManifest.xml"
    manifest.write_text(f'''<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="{PACKAGE}">
<application android:label="CropScan private parity probe" android:extractNativeLibs="true" />
<instrumentation android:name="pe.edu.cropscan.FusionProbe" android:targetPackage="{PACKAGE}" />
</manifest>''', encoding="utf-8")
    probe = work / "FusionProbe.java"
    probe.write_text(PROBE, encoding="utf-8")
    engine = Path(__file__).resolve().parents[1] / "android/app/src/fusion/java/pe/edu/cropscan/FusionEngine.java"
    aar = [args.ort_aar]
    for variant in ("litert", "litert-api"):
        runtime, = args.gradle.glob(f"caches/modules-2/files-2.1/com.google.ai.edge.litert/{variant}/1.4.0/*/{variant}-1.4.0.aar")
        aar.append(runtime)
    jars, natives = [], {}
    for index, path in enumerate(aar):
        with zipfile.ZipFile(path) as archive:
            jar = work / f"runtime{index}.jar"
            jar.write_bytes(archive.read("classes.jar"))
            jars.append(jar)
            for name in archive.namelist():
                if name.startswith(f"jni/{abi}/") and name.endswith(".so"):
                    natives[name.replace("jni/", "lib/", 1)] = archive.read(name)
    classes, dex = work / "classes", work / "dex"
    classes.mkdir()
    dex.mkdir()
    execute(args.java / "javac.exe", "-source", "8", "-target", "8", "-cp", os.pathsep.join(map(str, (platform, *jars))),
            "-d", classes, engine, probe)
    execute(args.java / "java.exe", "-cp", tools / "lib/d8.jar", "com.android.tools.r8.D8", "--lib", platform,
            "--min-api", "29", "--output", dex, *jars, *classes.rglob("*.class"))
    unsigned, aligned, signed = [work / name for name in ("unsigned.apk", "aligned.apk", "probe-private.apk")]
    execute(tools / "aapt2.exe", "link", "-o", unsigned, "-I", platform, "--manifest", manifest,
            "--min-sdk-version", "29", "--target-sdk-version", "36")
    with zipfile.ZipFile(unsigned, "a", compression=zipfile.ZIP_DEFLATED) as package:
        for name, data in natives.items():
            package.writestr(name, data)
        package.write(dex / "classes.dex", "classes.dex")
        for name in ("fusion-mobile.tflite", "fusion-dino.onnx", "fusion-head.json"):
            package.write(args.assets / name, f"assets/{name}")
        for slot, index in enumerate(indices):
            package.write(args.cache / "imagenes" / (rows[index]["sha256"] + ".png"), f"assets/fixtures/{slot:03}.png")
    execute(tools / "zipalign.exe", "-f", "4", unsigned, aligned)
    key = work / "probe.keystore"
    execute(args.java / "keytool.exe", "-genkeypair", "-storepass", "android", "-keypass", "android", "-keystore", key,
            "-keyalg", "RSA", "-alias", "probe", "-dname", "CN=CropScan private probe", "-validity", "3650")
    execute(args.java / "java.exe", "-jar", tools / "lib/apksigner.jar", "sign", "--ks", key, "--ks-pass", "pass:android",
            "--out", signed, aligned)
    return signed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "cache", "assets", "work", "output", "sdk", "java", "gradle", "ort_aar"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--device", default="emulator-5554")
    args = parser.parse_args()
    args.work.mkdir(parents=True)
    rows, descriptors = load(args.archive, args.cache)
    groups = {r["clase"]: r["grupo_origen"] for r in rows if r["particion"] == "test"}
    healthy = held_indices(rows, groups["sanas"], "sanas")
    positive = held_indices(rows, groups["con_queresa"], "con_queresa")
    controls, test = control_split(rows, healthy, 2026)
    indices = np.concatenate([controls, test, positive])
    exported = json.loads((args.assets / "fusion-head.json").read_bytes())
    desktop = descriptors[indices] @ np.array(exported["coefficient"]) + exported["intercept"]
    adb = (args.sdk / "platform-tools/adb.exe", "-s", args.device)
    offline = {setting: execute(*adb, "shell", "settings", "get", "global", setting)
               for setting in ("airplane_mode_on", "wifi_on", "mobile_data")}
    if list(offline.values()) != ["1", "0", "0"]:
        raise ValueError("Activa modo avión y desactiva Wi-Fi y datos para la evidencia offline")
    abi = execute(*adb, "shell", "getprop", "ro.product.cpu.abi")
    apk = build(args, args.work, rows, indices, abi)
    execute(*adb, "install", apk)
    output = execute(*adb, "shell", "am", "instrument", "-w", f"{PACKAGE}/pe.edu.cropscan.FusionProbe", timeout=300)
    if "INSTRUMENTATION_CODE: -1" not in output:
        raise ValueError(output)
    android = np.asarray(json.loads(re.search(r"scores=(\[[^\r\n]+\])", output).group(1)))
    if android.shape != desktop.shape or not np.isfinite(android).all():
        raise ValueError("La prueba Android devolvió puntajes inválidos")
    n = len(controls)
    labels = [0] * len(test) + [1] * len(positive)
    matrices = []
    classes = []
    for scores in (desktop, android):
        predicted = scores[n:] > np.max(scores[:n])
        matrix = np.zeros((2, 2), dtype=int)
        np.add.at(matrix, (labels, predicted.astype(int)), 1)
        matrices.append(matrix.tolist())
        classes.append(predicted)
    max_delta = float(np.max(np.abs(desktop - android)))
    disagreements = int(np.count_nonzero(classes[0] != classes[1]))
    evidence = {"semilla": 2026, "apk_verificacion_oculto_local": True, "referencias": n, "prueba": len(labels),
                "matriz_pc": matrices[0], "matriz_android": matrices[1], "predicciones_distintas": disagreements,
                "delta_max_abs_logit": max_delta, "paridad": disagreements == 0 and max_delta <= 1e-3,
                "api": execute(*adb, "shell", "getprop", "ro.build.version.sdk"), "abi": abi, "offline": offline,
                "segundos_total_inferencia": int(re.search(r"total_ms=(\d+)", output).group(1)) / 1000,
                "sha256_recursos": {p.name: digest(p) for p in args.assets.iterdir() if p.is_file()}}
    with args.output.open("x", encoding="utf-8") as target:
        json.dump(evidence, target, indent=2)
    print(json.dumps(evidence, indent=2))
    if not evidence["paridad"]:
        raise SystemExit(2)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        print((error.stdout or "") + (error.stderr or ""), file=sys.stderr)
        raise SystemExit(error.returncode)
