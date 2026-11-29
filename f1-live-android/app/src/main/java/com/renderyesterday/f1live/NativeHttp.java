package com.renderyesterday.f1live;

import android.os.Handler;
import android.os.Looper;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * Native HTTP-brug voor de pagina. Reden: OpenF1 stuurt 401-antwoorden zonder CORS-headers,
 * waardoor fetch() in de WebView alleen "Failed to fetch" geeft. Hier krijgt de pagina de
 * echte statuscode en body. Alleen https://api.openf1.org/v1/ is toegestaan.
 */
final class NativeHttp {

    private static final String ALLOWED_PREFIX = "https://api.openf1.org/v1/";
    private static final int MAX_BYTES = 20 * 1024 * 1024;

    private final WebView web;
    private final Handler main = new Handler(Looper.getMainLooper());
    private final ExecutorService pool = Executors.newFixedThreadPool(2);

    NativeHttp(WebView web) {
        this.web = web;
    }

    @JavascriptInterface
    public void get(final String id, final String url, final String token) {
        pool.execute(() -> {
            int status;
            String body;
            try {
                if (id == null || !id.matches("[A-Za-z0-9_-]{1,32}")) {
                    throw new IllegalArgumentException("ongeldig request-id");
                }
                if (url == null || !url.startsWith(ALLOWED_PREFIX) || url.matches(".*[\\s\\r\\n].*")) {
                    throw new IllegalArgumentException("URL niet toegestaan");
                }
                HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
                try {
                    c.setConnectTimeout(15000);
                    c.setReadTimeout(60000);
                    c.setInstanceFollowRedirects(false);
                    c.setRequestProperty("Accept", "application/json");
                    if (token != null) {
                        String t = token.replaceAll("[\\r\\n\\s]", "");
                        if (!t.isEmpty()) {
                            c.setRequestProperty("Authorization", "Bearer " + t);
                        }
                    }
                    status = c.getResponseCode();
                    InputStream in = status >= 400 ? c.getErrorStream() : c.getInputStream();
                    body = in == null ? "" : readAll(in);
                } finally {
                    c.disconnect();
                }
            } catch (Exception e) {
                status = -2;
                body = String.valueOf(e.getMessage());
            }
            final String js = "window.__nativeHttpResult(" + JSONObject.quote(id == null ? "" : id)
                    + "," + status + "," + JSONObject.quote(body) + ")";
            main.post(() -> web.evaluateJavascript(js, null));
        });
    }

    private static String readAll(InputStream in) throws java.io.IOException {
        try (InputStream is = in) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buf = new byte[16 * 1024];
            int n;
            while ((n = is.read(buf)) > 0) {
                out.write(buf, 0, n);
                if (out.size() > MAX_BYTES) {
                    throw new java.io.IOException("antwoord te groot");
                }
            }
            return out.toString(StandardCharsets.UTF_8.name());
        }
    }
}
