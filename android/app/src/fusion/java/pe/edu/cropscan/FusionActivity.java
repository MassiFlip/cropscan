package pe.edu.cropscan;

import androidx.annotation.NonNull;
import io.flutter.embedding.android.FlutterActivity;
import io.flutter.embedding.engine.FlutterEngine;
import io.flutter.plugin.common.BinaryMessenger;
import io.flutter.plugin.common.MethodChannel;
import io.flutter.plugin.common.StandardMethodCodec;

public final class FusionActivity extends FlutterActivity {
    private MethodChannel channel;
    private FusionEngine engine;
    private boolean closed;

    @Override public void configureFlutterEngine(@NonNull FlutterEngine flutterEngine) {
        super.configureFlutterEngine(flutterEngine);
        BinaryMessenger messenger = flutterEngine.getDartExecutor().getBinaryMessenger();
        channel = new MethodChannel(messenger, "pe.edu.cropscan/fusion_c10", StandardMethodCodec.INSTANCE,
                                    messenger.makeBackgroundTaskQueue());
        channel.setMethodCallHandler((call, result) -> {
            if (!call.method.equals("score")) {
                result.notImplemented();
                return;
            }
            if (!(call.arguments instanceof byte[]) || ((byte[]) call.arguments).length == 0) {
                result.error("invalid_photo", null, null);
                return;
            }
            try {
                synchronized (this) {
                    if (closed) throw new IllegalStateException("Fusion activity closed");
                    if (engine == null) engine = new FusionEngine(getApplicationContext());
                    result.success(engine.score((byte[]) call.arguments));
                }
            } catch (Exception | LinkageError error) {
                android.util.Log.e("CropScanFusion", "Local fusion inference failed", error);
                result.error("fusion_failed", null, null);
            }
        });
    }

    @Override public void cleanUpFlutterEngine(@NonNull FlutterEngine flutterEngine) {
        if (channel != null) channel.setMethodCallHandler(null);
        // An inference may still be completing on the background Flutter task queue.
        new Thread(() -> {
            synchronized (this) {
                closed = true;
                if (engine != null) {
                    try { engine.close(); }
                    catch (Exception error) { android.util.Log.w("CropScanFusion", "Closing fusion", error); }
                    engine = null;
                }
            }
        }).start();
        super.cleanUpFlutterEngine(flutterEngine);
    }
}
