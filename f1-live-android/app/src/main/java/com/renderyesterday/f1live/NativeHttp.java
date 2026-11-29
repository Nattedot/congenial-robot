package com.renderyesterday.f1live;

import android.content.Context;
import android.content.SharedPreferences;
import android.os.Handler;
import android.os.Looper;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

/**
 * Native HTTP-brug voor de pagina.
 *
 * - OpenF1 stuurt 401-antwoorden zonder CORS-headers; hier krijgt de pagina de echte status en body.
 * - Inloggen: POST /token (form-urlencoded, username + password) geeft een access-token dat 1 uur
 *   geldig is (bron: openf1.org/auth). Dat token wordt hier opgehaald, in het geheugen bewaard,
 *   automatisch vernieuwd en als Bearer meegestuurd. Gebruikersnaam en wachtwoord staan
 *   versleuteld (Android Keystore, AES-GCM) en komen nooit terug in de webpagina.
 * - Alleen https://api.openf1.org/ is toegestaan.
 */
final class NativeHttp {

    private static final String BASE = "https://api.openf1.org/";
    private static final String API_PREFIX = BASE + "v1/";
    private static final String TOKEN_URL = BASE + "token";
    private static final int MAX_BYTES = 20 * 1024 * 1024;
    private static final String KEY_ALIAS = "f1live_credentials_key";
    private static final String PREFS = "f1live_secure";
    private static final String PREF_CRED = "cred";

    private final Context ctx;
    private final WebView web;
    private final Handler main = new Handler(Looper.getMainLooper());
    private final ExecutorService pool = Executors.newFixedThreadPool(2);

    private String accessToken;
    private long tokenExpiresAt;

    NativeHttp(Context ctx, WebView web) {
        this.ctx = ctx.getApplicationContext();
        this.web = web;
    }

    /* ---------------------------------------------------------------- JS-API */

    /** GET op de OpenF1 REST-API. Resultaat via window.__nativeHttpResult(id, status, body). */
    @JavascriptInterface
    public void get(final String id, final String url) {
        pool.execute(() -> {
            int status;
            String body;
            try {
                checkId(id);
                if (url == null || !url.startsWith(API_PREFIX) || url.matches(".*[\\s\\r\\n].*")) {
                    throw new IllegalArgumentException("URL niet toegestaan");
                }
                String token = hasCredentialsInternal() ? token(false) : null;
                Response r = request("GET", url, null, token);
                if (r.status == 401 && token != null) {      // token verlopen of ingetrokken: één keer opnieuw
                    token = token(true);
                    r = request("GET", url, null, token);
                }
                status = r.status;
                body = r.body;
            } catch (LoginException e) {
                status = -3;
                body = e.getMessage();
            } catch (Exception e) {
                status = -2;
                body = String.valueOf(e.getMessage());
            }
            deliver(id, status, body);
        });
    }

    /** Slaat gegevens versleuteld op en test direct de login. Resultaat via __nativeHttpResult. */
    @JavascriptInterface
    public void saveCredentialsAndLogin(final String id, final String username, final String password) {
        pool.execute(() -> {
            int status;
            String body;
            try {
                checkId(id);
                String u = username == null ? "" : username.trim();
                String p = password == null ? "" : password;
                if (u.isEmpty() || p.isEmpty()) {
                    throw new LoginException("Vul gebruikersnaam en wachtwoord in.");
                }
                synchronized (this) {
                    accessToken = null;
                }
                token(false, u, p);              // gooit LoginException bij falen
                saveCredentials(u, p);           // pas opslaan als het inloggen werkt
                status = 200;
                body = "ok";
            } catch (LoginException e) {
                status = -3;
                body = e.getMessage();
            } catch (Exception e) {
                status = -2;
                body = String.valueOf(e.getMessage());
            }
            deliver(id, status, body);
        });
    }

    @JavascriptInterface
    public boolean hasCredentials() {
        return hasCredentialsInternal();
    }

    @JavascriptInterface
    public void clearCredentials() {
        ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().remove(PREF_CRED).apply();
        synchronized (this) {
            accessToken = null;
        }
    }

    /* ------------------------------------------------------------ intern: HTTP */

    private static final class Response {
        final int status;
        final String body;

        Response(int status, String body) {
            this.status = status;
            this.body = body;
        }
    }

    private static final class LoginException extends Exception {
        LoginException(String m) {
            super(m);
        }
    }

    private static void checkId(String id) {
        if (id == null || !id.matches("[A-Za-z0-9_-]{1,32}")) {
            throw new IllegalArgumentException("ongeldig request-id");
        }
    }

    private void deliver(String id, int status, String body) {
        final String js = "window.__nativeHttpResult(" + JSONObject.quote(id == null ? "" : id)
                + "," + status + "," + JSONObject.quote(body == null ? "" : body) + ")";
        main.post(() -> web.evaluateJavascript(js, null));
    }

    private Response request(String method, String url, String formBody, String bearer) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        try {
            c.setRequestMethod(method);
            c.setConnectTimeout(15000);
            c.setReadTimeout(60000);
            c.setInstanceFollowRedirects(false);
            c.setRequestProperty("Accept", "application/json");
            if (bearer != null && !bearer.isEmpty()) {
                c.setRequestProperty("Authorization", "Bearer " + bearer.replaceAll("[\\r\\n\\s]", ""));
            }
            if (formBody != null) {
                byte[] data = formBody.getBytes(StandardCharsets.UTF_8);
                c.setDoOutput(true);
                c.setRequestProperty("Content-Type", "application/x-www-form-urlencoded");
                c.setFixedLengthStreamingMode(data.length);
                try (OutputStream os = c.getOutputStream()) {
                    os.write(data);
                }
            }
            int status = c.getResponseCode();
            InputStream in = status >= 400 ? c.getErrorStream() : c.getInputStream();
            return new Response(status, in == null ? "" : readAll(in));
        } finally {
            c.disconnect();
        }
    }

    private static String readAll(InputStream in) throws IOException {
        try (InputStream is = in) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buf = new byte[16 * 1024];
            int n;
            while ((n = is.read(buf)) > 0) {
                out.write(buf, 0, n);
                if (out.size() > MAX_BYTES) {
                    throw new IOException("antwoord te groot");
                }
            }
            return out.toString(StandardCharsets.UTF_8.name());
        }
    }

    /* ------------------------------------------------------------ intern: token */

    private String token(boolean force) throws Exception {
        return token(force, null, null);
    }

    private synchronized String token(boolean force, String user, String pass) throws Exception {
        if (!force && user == null && accessToken != null
                && System.currentTimeMillis() < tokenExpiresAt - 60_000L) {
            return accessToken;
        }
        if (user == null) {
            String[] cred = loadCredentials();
            if (cred == null) {
                return null;
            }
            user = cred[0];
            pass = cred[1];
        }
        String form = "username=" + URLEncoder.encode(user, "UTF-8")
                + "&password=" + URLEncoder.encode(pass, "UTF-8");
        Response r = request("POST", TOKEN_URL, form, null);
        if (r.status != 200) {
            String detail = r.body;
            try {
                detail = new JSONObject(r.body).optString("detail", r.body);
            } catch (Exception ignored) {
                // body is geen JSON; ruwe tekst tonen
            }
            if (r.status == 401 || r.status == 400 || r.status == 403 || r.status == 422) {
                throw new LoginException("Inloggen bij OpenF1 mislukt (HTTP " + r.status + "): " + detail);
            }
            throw new IOException("Token-aanvraag gaf HTTP " + r.status + ": " + detail);
        }
        JSONObject j = new JSONObject(r.body);
        String t = j.optString("access_token", "");
        if (t.isEmpty()) {
            throw new IOException("Token-antwoord bevat geen access_token");
        }
        accessToken = t;
        tokenExpiresAt = System.currentTimeMillis() + j.optLong("expires_in", 3600L) * 1000L;
        return accessToken;
    }

    /* ------------------------------------------- intern: versleutelde opslag */

    private boolean hasCredentialsInternal() {
        return ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).contains(PREF_CRED);
    }

    private static SecretKey secretKey() throws Exception {
        KeyStore ks = KeyStore.getInstance("AndroidKeyStore");
        ks.load(null);
        if (!ks.containsAlias(KEY_ALIAS)) {
            KeyGenerator kg = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");
            kg.init(new KeyGenParameterSpec.Builder(KEY_ALIAS,
                    KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
                    .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                    .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                    .setKeySize(256)
                    .build());
            return kg.generateKey();
        }
        return (SecretKey) ks.getKey(KEY_ALIAS, null);
    }

    private void saveCredentials(String user, String pass) throws Exception {
        JSONObject j = new JSONObject();
        j.put("u", user);
        j.put("p", pass);
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, secretKey());
        byte[] ct = cipher.doFinal(j.toString().getBytes(StandardCharsets.UTF_8));
        String stored = Base64.encodeToString(cipher.getIV(), Base64.NO_WRAP) + ":"
                + Base64.encodeToString(ct, Base64.NO_WRAP);
        SharedPreferences sp = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        if (!sp.edit().putString(PREF_CRED, stored).commit()) {
            throw new IOException("Opslaan van inloggegevens mislukt");
        }
    }

    private String[] loadCredentials() throws Exception {
        String stored = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(PREF_CRED, null);
        if (stored == null) {
            return null;
        }
        String[] parts = stored.split(":");
        if (parts.length != 2) {
            throw new LoginException("Opgeslagen inloggegevens zijn onleesbaar; log opnieuw in.");
        }
        try {
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.DECRYPT_MODE, secretKey(),
                    new GCMParameterSpec(128, Base64.decode(parts[0], Base64.NO_WRAP)));
            JSONObject j = new JSONObject(new String(
                    cipher.doFinal(Base64.decode(parts[1], Base64.NO_WRAP)), StandardCharsets.UTF_8));
            return new String[]{j.getString("u"), j.getString("p")};
        } catch (Exception e) {
            // o.a. na herinstallatie of gewijzigde schermvergrendeling: sleutel onbruikbaar
            clearCredentials();
            throw new LoginException("Opgeslagen inloggegevens konden niet worden gelezen; log opnieuw in.");
        }
    }
}
