package com.renderyesterday.audiodiag;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

/**
 * Voert een shell-script uit via een prefix (bv. {"su","-c"}) met timeout en uitvoerlimiet.
 * Bewust zonder Android-afhankelijkheden, zodat het ook op een gewone JVM te testen is.
 */
final class ShellRunner {

    static final class Result {
        final int exit;          // -1 = niet kunnen starten, -2 = timeout
        final String out;
        final boolean truncated;

        Result(int exit, String out, boolean truncated) {
            this.exit = exit;
            this.out = out;
            this.truncated = truncated;
        }
    }

    private ShellRunner() {
    }

    static Result run(String[] prefix, String script, long timeoutMs, int maxBytes) {
        List<String> cmd = new ArrayList<>();
        for (String p : prefix) {
            cmd.add(p);
        }
        cmd.add(script);
        final Process proc;
        try {
            proc = new ProcessBuilder(cmd).redirectErrorStream(true).start();
        } catch (IOException e) {
            return new Result(-1, "Kon '" + prefix[0] + "' niet starten: " + e.getMessage()
                    + "\nIs dit toestel geroot en is root aan deze app toegestaan?", false);
        }
        try {
            proc.getOutputStream().close();
        } catch (IOException ignored) {
            // stdin sluiten is best effort
        }
        final ByteArrayOutputStream buf = new ByteArrayOutputStream();
        final boolean[] truncated = {false};
        Thread reader = new Thread(() -> {
            byte[] chunk = new byte[16 * 1024];
            try (InputStream in = proc.getInputStream()) {
                int n;
                while ((n = in.read(chunk)) > 0) {
                    synchronized (buf) {
                        int room = maxBytes - buf.size();
                        if (room > 0) {
                            buf.write(chunk, 0, Math.min(room, n));
                        }
                        if (n > room) {
                            truncated[0] = true;   // blijven lezen zodat het proces niet blokkeert
                        }
                    }
                }
            } catch (IOException ignored) {
                // stream gesloten door destroy()
            }
        }, "shell-reader");
        reader.start();
        int exit;
        try {
            if (proc.waitFor(timeoutMs, TimeUnit.MILLISECONDS)) {
                exit = proc.exitValue();
            } else {
                proc.destroyForcibly();
                exit = -2;
            }
            reader.join(2000);
        } catch (InterruptedException e) {
            proc.destroyForcibly();
            Thread.currentThread().interrupt();
            exit = -2;
        }
        String text;
        synchronized (buf) {
            text = new String(buf.toByteArray(), StandardCharsets.UTF_8);
        }
        return new Result(exit, text, truncated[0]);
    }
}
