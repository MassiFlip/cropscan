package pe.edu.cropscan;

import ai.onnxruntime.OnnxTensor;
import ai.onnxruntime.OnnxValue;
import ai.onnxruntime.OrtEnvironment;
import ai.onnxruntime.OrtSession;
import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.ColorSpace;
import android.graphics.ImageDecoder;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.FloatBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.Map;
import org.json.JSONArray;
import org.json.JSONObject;
import org.tensorflow.lite.Interpreter;

/** CPU implementation of fusion_local/C10. Reports a logit and a canonical image hash. */
final class FusionEngine implements AutoCloseable {
    private static final int PHOTO = 160;
    private static final int DINO = 224;
    private static final int PATCH = 384;
    private static final int MOBILE = 576;
    private final OrtEnvironment environment = OrtEnvironment.getEnvironment();
    private final OrtSession dino;
    private final String inputName;
    private final String outputName;
    private final Interpreter mobile;
    private final double[] coefficient = new double[PATCH * 2 + MOBILE];
    private final double intercept;

    FusionEngine(Context context) throws Exception {
        JSONObject head;
        try (InputStream stream = context.getAssets().open("fusion-head.json")) {
            head = new JSONObject(new String(read(stream), StandardCharsets.UTF_8));
        }
        JSONArray labels = head.getJSONArray("labels");
        if (head.getInt("version") != 1 || !head.getString("model").equals("fusion_local/C10") ||
            !head.getBoolean("training_excludes_historical_test") ||
            !head.getString("calibration").equals("max_healthy_reference_margin_0") || labels.length() != 2 ||
            !labels.getString(0).equals("no_visible_signs") || !labels.getString(1).equals("possible_scale")) {
            throw new IllegalArgumentException("Incompatible fusion model metadata");
        }
        JSONArray vector = head.getJSONArray("coefficient");
        if (vector.length() != coefficient.length) throw new IllegalArgumentException("Invalid logistic head");
        for (int i = 0; i < coefficient.length; i++) coefficient[i] = vector.getDouble(i);
        intercept = head.getDouble("intercept");

        byte[] lite;
        try (InputStream stream = context.getAssets().open("fusion-mobile.tflite")) {
            lite = read(stream);
        }
        ByteBuffer buffer = ByteBuffer.allocateDirect(lite.length).order(ByteOrder.nativeOrder());
        buffer.put(lite).rewind();
        Interpreter embedder = new Interpreter(buffer, new Interpreter.Options().setNumThreads(2));
        File modelFile = File.createTempFile("fusion-dino-", ".onnx", context.getCacheDir());
        try {
            embedder.allocateTensors();
            if (!Arrays.equals(embedder.getInputTensor(0).shape(), new int[]{1, PHOTO, PHOTO, 3}) ||
                !Arrays.equals(embedder.getOutputTensor(0).shape(), new int[]{1, MOBILE})) {
                throw new IllegalStateException("MobileNet tensor contract mismatch");
            }
            try (InputStream stream = context.getAssets().open("fusion-dino.onnx");
                 FileOutputStream local = new FileOutputStream(modelFile)) {
                copy(stream, local);
            }
            try (OrtSession.SessionOptions options = new OrtSession.SessionOptions()) {
                options.setIntraOpNumThreads(3);
                options.setInterOpNumThreads(1);
                dino = environment.createSession(modelFile.getAbsolutePath(), options);
            }
        } catch (Exception | LinkageError error) {
            embedder.close();
            throw error;
        } finally {
            modelFile.delete();
        }
        mobile = embedder;
        inputName = dino.getInputNames().iterator().next();
        outputName = "last_hidden_state";
        if (!dino.getOutputNames().contains(outputName)) {
            close();
            throw new IllegalStateException("DINOv2 patch output unavailable");
        }
    }

    synchronized Map<String, Object> score(byte[] photo) throws Exception {
        int[] rgb = decode(photo);
        int[] crop = new int[104 * 104];
        for (int y = 0; y < 104; y++) System.arraycopy(rgb, (y + 28) * PHOTO + 28, crop, y * 104, 104);
        int[] mobilePixels = resize(crop, 104, 104, PHOTO, false);
        ByteBuffer mobileInput = ByteBuffer.allocateDirect(PHOTO * PHOTO * 12).order(ByteOrder.nativeOrder());
        for (int pixel : mobilePixels) {
            mobileInput.putFloat((pixel >> 16) & 255);
            mobileInput.putFloat((pixel >> 8) & 255);
            mobileInput.putFloat(pixel & 255);
        }
        mobileInput.rewind();
        float[][] mobileFeatures = new float[1][MOBILE];
        mobile.run(mobileInput, mobileFeatures);
        normalize(mobileFeatures[0]);

        int[] pixels224 = resize(rgb, PHOTO, PHOTO, DINO, true);
        float[] input = new float[DINO * DINO * 3];
        float[] mean = {.485f, .456f, .406f};
        float[] std = {.229f, .224f, .225f};
        for (int channel = 0; channel < 3; channel++) {
            int shift = 16 - channel * 8;
            for (int i = 0; i < pixels224.length; i++) {
                input[channel * pixels224.length + i] = (((pixels224[i] >> shift) & 255) / 255f - mean[channel]) / std[channel];
            }
        }
        float[] features = new float[coefficient.length];
        try (OnnxTensor tensor = OnnxTensor.createTensor(environment, FloatBuffer.wrap(input), new long[]{1, 3, DINO, DINO});
             OrtSession.Result outputs = dino.run(Collections.singletonMap(inputName, tensor), Collections.singleton(outputName))) {
            OnnxValue value = outputs.get(outputName).get();
            float[][][] hidden = (float[][][]) value.getValue();
            if (hidden.length != 1 || hidden[0].length != 257 || hidden[0][0].length != PATCH) {
                throw new IllegalStateException("Unexpected DINOv2 embedding shape");
            }
            copyDino(hidden[0], features);
        }
        System.arraycopy(mobileFeatures[0], 0, features, PATCH * 2, MOBILE);
        normalize(features);
        double score = intercept;
        for (int i = 0; i < coefficient.length; i++) score += coefficient[i] * features[i];
        if (!Double.isFinite(score)) throw new IllegalStateException("Nonfinite fusion score");
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        for (int pixel : rgb) {
            digest.update((byte) (pixel >> 16));
            digest.update((byte) (pixel >> 8));
            digest.update((byte) pixel);
        }
        StringBuilder hex = new StringBuilder();
        for (byte part : digest.digest()) hex.append(String.format(java.util.Locale.ROOT, "%02x", part & 255));
        Map<String, Object> result = new HashMap<>();
        result.put("score", score);
        result.put("hash", hex.toString());
        return result;
    }

    private static int[] decode(byte[] photo) throws Exception {
        Bitmap bitmap = ImageDecoder.decodeBitmap(ImageDecoder.createSource(ByteBuffer.wrap(photo)), (decoder, info, src) -> {
            long pixels = (long) info.getSize().getWidth() * info.getSize().getHeight();
            if (pixels > 20_000_000) throw new IllegalArgumentException("Image exceeds fusion limit");
            decoder.setAllocator(ImageDecoder.ALLOCATOR_SOFTWARE);
            decoder.setTargetColorSpace(ColorSpace.get(ColorSpace.Named.SRGB));
        });
        try {
            int width = bitmap.getWidth(), height = bitmap.getHeight();
            int[] rgb = new int[width * height];
            bitmap.getPixels(rgb, 0, width, 0, 0, width, height);
            for (int pixel : rgb) {
                if ((pixel >>> 24) != 255) throw new IllegalArgumentException("Opaque RGB required");
            }
            return resize(rgb, width, height, PHOTO, false);
        } finally {
            bitmap.recycle();
        }
    }

    private static void copyDino(float[][] hidden, float[] output) {
        float[][] unit = new float[256][];
        for (int i = 0; i < 256; i++) {
            unit[i] = hidden[i + 1].clone();
            normalize(unit[i]);
        }
        Integer[] candidates = new Integer[144];
        double[] changes = new double[256];
        float[] center = new float[PATCH], detail = new float[PATCH];
        int current = 0;
        for (int row = 2; row < 14; row++) {
            for (int col = 2; col < 14; col++) {
                int index = 16 * row + col;
                candidates[current++] = index;
                double change = 0;
                for (int feature = 0; feature < PATCH; feature++) {
                    center[feature] += hidden[index + 1][feature];
                    float sum = 0;
                    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
                        sum += unit[index + y * 16 + x][feature];
                    }
                    float difference = unit[index][feature] - sum / 9;
                    change += difference * difference;
                }
                changes[index] = change;
            }
        }
        Arrays.sort(candidates, Comparator.comparingDouble((Integer index) -> changes[index]).reversed());
        for (int i = 0; i < 16; i++) for (int feature = 0; feature < PATCH; feature++) {
            detail[feature] += hidden[candidates[i] + 1][feature];
        }
        for (int i = 0; i < PATCH; i++) {
            center[i] /= 144;
            detail[i] /= 16;
        }
        normalize(detail);
        normalize(center);
        System.arraycopy(detail, 0, output, 0, PATCH);
        System.arraycopy(center, 0, output, PATCH, PATCH);
    }

    private static void normalize(float[] vector) {
        double squared = 0;
        for (float value : vector) squared += value * (double) value;
        float norm = (float) Math.max(Math.sqrt(squared), 1e-6);
        for (int i = 0; i < vector.length; i++) vector[i] /= norm;
    }

    // Separable linear/cubic sampling with 8-bit rounding between passes, as in Pillow.
    private static int[] resize(int[] pixels, int width, int height, int output, boolean cubic) {
        if (width == output && height == output) return pixels;
        int[] horizontal = pass(pixels, width, height, output, cubic, false);
        return pass(horizontal, height, output, output, cubic, true);
    }

    private static int[] pass(int[] pixels, int length, int cross, int output, boolean cubic, boolean vertical) {
        if (length == output) return pixels;
        double scale = (double) length / output;
        double filterScale = Math.max(1, scale);
        double support = (cubic ? 2 : 1) * filterScale;
        int[] target = new int[output * cross];
        for (int i = 0; i < output; i++) {
            double center = (i + .5) * scale;
            int start = Math.max(0, (int) (center - support + .5));
            int end = Math.min(length, (int) (center + support + .5));
            double[] weight = new double[end - start];
            double sum = 0;
            for (int j = 0; j < weight.length; j++) {
                double x = Math.abs((j + start - center + .5) / filterScale);
                if (!cubic) weight[j] = Math.max(0, 1 - x);
                else if (x < 1) weight[j] = ((1.5 * x - 2.5) * x) * x + 1;
                else if (x < 2) weight[j] = ((-.5 * x + 2.5) * x - 4) * x + 2;
                sum += weight[j];
            }
            int[] fixed = new int[weight.length];
            for (int j = 0; j < weight.length; j++) {
                double normalized = weight[j] / sum * (1 << 22);
                fixed[j] = (int) (normalized + (normalized < 0 ? -.5 : .5));
            }
            for (int line = 0; line < cross; line++) {
                int r = 1 << 21, g = r, b = r;
                for (int j = 0; j < fixed.length; j++) {
                    int source = vertical ? (start + j) * cross + line : line * length + start + j;
                    int value = pixels[source], factor = fixed[j];
                    r += ((value >> 16) & 255) * factor;
                    g += ((value >> 8) & 255) * factor;
                    b += (value & 255) * factor;
                }
                int destination = vertical ? i * cross + line : line * output + i;
                target[destination] = 0xff000000 | clip(r >> 22) << 16 | clip(g >> 22) << 8 | clip(b >> 22);
            }
        }
        return target;
    }

    private static int clip(int value) { return Math.max(0, Math.min(255, value)); }

    private static byte[] read(InputStream source) throws Exception {
        ByteArrayOutputStream output = new ByteArrayOutputStream();
        copy(source, output);
        return output.toByteArray();
    }

    private static void copy(InputStream source, OutputStream output) throws Exception {
        byte[] buffer = new byte[64 * 1024];
        int size;
        while ((size = source.read(buffer)) != -1) output.write(buffer, 0, size);
    }

    @Override public synchronized void close() throws Exception {
        try { dino.close(); } finally { mobile.close(); }
    }
}
