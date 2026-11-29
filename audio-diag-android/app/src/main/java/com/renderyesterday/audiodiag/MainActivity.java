package com.renderyesterday.audiodiag;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.Typeface;
import android.net.Uri;
import android.os.Bundle;
import android.os.Environment;
import android.provider.MediaStore;
import android.text.InputType;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Knoppen in plaats van volumetoetsen: draait de audiodiagnostiek via su en toont de uitvoer. */
public class MainActivity extends Activity {

    private static final String[] SU = {"su", "-c"};
    private static final int MAX_BYTES = 3 * 1024 * 1024;
    private static final int MAX_SHOWN_CHARS = 400_000;
    private static final int BG = 0xFF0B0D12, CARD = 0xFF1D2331, TEXT = 0xFFE8ECF4, MUTED = 0xFF8B94A8;

    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private TextView status, output;
    private ScrollView outScroll;
    private EditText tmId, tmFilter;
    private volatile boolean busy;
    private String lastText = "";
    private String lastTitle = "";

    @Override
    @SuppressWarnings("deprecation")
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(BG);
        root.setOnApplyWindowInsetsListener((v, insets) -> {
            v.setPadding(insets.getSystemWindowInsetLeft() + dp(12), insets.getSystemWindowInsetTop() + dp(8),
                    insets.getSystemWindowInsetRight() + dp(12), insets.getSystemWindowInsetBottom() + dp(8));
            return insets;
        });
        setContentView(root);

        TextView title = text("Audio Diag", 20, TEXT, true);
        root.addView(title);
        status = text("Root controleren…", 13, MUTED, false);
        root.addView(status);

        // Knoppen (scrollbaar, neemt maximaal ~45% van het scherm)
        LinearLayout buttons = new LinearLayout(this);
        buttons.setOrientation(LinearLayout.VERTICAL);
        buttons.addView(row(btn("Bit-perfect (ALSA HW)", v -> run("Bit-perfect (ALSA HW)", Commands.BIT_PERFECT, 30_000, null)),
                btn("Bluetooth & codec", v -> run("Bluetooth & codec", Commands.BLUETOOTH, 30_000, null))));
        buttons.addView(row(btn("Effect chains", v -> run("Effect chains", Commands.EFFECTS, 30_000, null)),
                btn("Volledige dump", v -> run("Volledige dump", Commands.FULL_DUMP, 60_000, null))));

        LinearLayout tm = new LinearLayout(this);
        tm.setOrientation(LinearLayout.HORIZONTAL);
        tm.setGravity(Gravity.CENTER_VERTICAL);
        tmId = field("14", "item", true);
        tmId.setLayoutParams(new LinearLayout.LayoutParams(dp(80), ViewGroup.LayoutParams.WRAP_CONTENT));
        tm.addView(tmId);
        tm.addView(weight(btn("Tinymix check", v -> {
            String s = Commands.tinymixGet(tmId.getText().toString());
            if (s == null) {
                toast("Alleen een nummer of naam met letters, cijfers en - _ . : /");
                return;
            }
            run("Tinymix item " + tmId.getText().toString().trim(), s, 30_000, null);
        })));
        buttons.addView(tm);

        LinearLayout tl = new LinearLayout(this);
        tl.setOrientation(LinearLayout.HORIZONTAL);
        tl.setGravity(Gravity.CENTER_VERTICAL);
        tmFilter = field("", "filter (bv. speaker)", false);
        tmFilter.setLayoutParams(new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        tl.addView(tmFilter);
        tl.addView(btn("Tinymix lijst", v -> run("Tinymix lijst", Commands.TINYMIX_LIST, 30_000,
                tmFilter.getText().toString().trim())));
        buttons.addView(tl);

        buttons.addView(row(btn("Audio herstarten", v -> confirmRestart()),
                btn("Rapport opslaan", v -> saveReport())));
        ScrollView bs = new ScrollView(this);
        bs.addView(buttons);
        root.addView(bs, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 0.45f));

        LinearLayout actions = new LinearLayout(this);
        actions.setOrientation(LinearLayout.HORIZONTAL);
        actions.addView(weight(btn("Kopieer", v -> copy())));
        actions.addView(weight(btn("Delen", v -> share())));
        root.addView(actions);

        output = text("Kies een knop. Alle controles zijn alleen-lezen, behalve 'Audio herstarten'.", 11, TEXT, false);
        output.setTypeface(Typeface.MONOSPACE);
        output.setTextIsSelectable(true);
        outScroll = new ScrollView(this);
        outScroll.addView(output);
        root.addView(outScroll, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 0.55f));

        checkRoot();
    }

    /* ----------------------------------------------------------- acties */

    private void checkRoot() {
        worker.execute(() -> {
            ShellRunner.Result r = ShellRunner.run(SU, "id", 20_000, 4096);
            String msg;
            if (r.exit == 0 && r.out.contains("uid=0")) {
                msg = "Root: OK";
            } else if (r.exit == -2) {
                msg = "Root: geen antwoord (geef root-toestemming in je root-manager en tik opnieuw)";
            } else {
                msg = "Root: NIET beschikbaar. " + r.out.trim();
            }
            runOnUiThread(() -> status.setText(msg));
        });
    }

    private void run(String title, String script, long timeoutMs, String filter) {
        if (busy) {
            toast("Nog bezig met de vorige opdracht");
            return;
        }
        busy = true;
        status.setText("Bezig: " + title + " …");
        output.setText("");
        worker.execute(() -> {
            ShellRunner.Result r = ShellRunner.run(SU, script, timeoutMs, MAX_BYTES);
            String body = r.out;
            if (filter != null && !filter.isEmpty()) {
                StringBuilder sb = new StringBuilder();
                String f = filter.toLowerCase(Locale.ROOT);
                for (String line : body.split("\n")) {
                    if (line.toLowerCase(Locale.ROOT).contains(f)) {
                        sb.append(line).append('\n');
                    }
                }
                body = "(gefilterd op '" + filter + "')\n" + (sb.length() == 0 ? "geen regels gevonden\n" : sb);
            }
            StringBuilder t = new StringBuilder("### ").append(title).append("\n\n").append(body);
            if (r.truncated) {
                t.append("\n[uitvoer afgekapt op ").append(MAX_BYTES / 1024).append(" kB]");
            }
            if (r.exit == -2) {
                t.append("\n[TIMEOUT: opdracht na ").append(timeoutMs / 1000).append(" s afgebroken]");
            } else if (r.exit != 0) {
                t.append("\n[exitcode ").append(r.exit).append("]");
            }
            final String text = t.toString();
            runOnUiThread(() -> {
                busy = false;
                lastTitle = title;
                lastText = text;
                String shown = text.length() > MAX_SHOWN_CHARS
                        ? text.substring(0, MAX_SHOWN_CHARS) + "\n[… rest zie Kopieer/Delen/Opslaan]" : text;
                output.setText(shown);
                outScroll.scrollTo(0, 0);
                status.setText(title + ": klaar");
            });
        });
    }

    private void confirmRestart() {
        new AlertDialog.Builder(this)
                .setTitle("Audio herstarten?")
                .setMessage("De audioserver wordt herstart. Muziek stopt kort; apps die geluid afspelen kunnen opnieuw moeten starten.")
                .setPositiveButton("Herstart", (d, w) -> run("Audio herstarten", Commands.RESTART, 20_000, null))
                .setNegativeButton("Annuleer", null)
                .show();
    }

    private void saveReport() {
        String script = "echo 'Audio Diag-rapport'; date; echo; getprop ro.product.model; getprop ro.build.fingerprint; echo\n"
                + "echo '########## BIT-PERFECT'\n" + Commands.BIT_PERFECT
                + "\necho; echo '########## BLUETOOTH'\n" + Commands.BLUETOOTH
                + "\necho; echo '########## EFFECTEN'\n" + Commands.EFFECTS
                + "\necho; echo '########## DUMP'\n" + Commands.FULL_DUMP;
        if (busy) {
            toast("Nog bezig met de vorige opdracht");
            return;
        }
        busy = true;
        status.setText("Rapport maken…");
        worker.execute(() -> {
            ShellRunner.Result r = ShellRunner.run(SU, script, 120_000, MAX_BYTES);
            String name = "AudioDiag_" + new SimpleDateFormat("yyyyMMdd_HHmmss", Locale.US).format(new Date()) + ".txt";
            String msg;
            try {
                Uri uri = writeDownload(name, r.out);
                lastSavedUri = uri;
                msg = "Opgeslagen in Downloads: " + name;
            } catch (Exception e) {
                msg = "Opslaan mislukt: " + e.getMessage();
            }
            final String m = msg;
            runOnUiThread(() -> {
                busy = false;
                status.setText(m);
                output.setText(m + "\n\nTik op 'Delen' om het bestand te versturen.");
                lastTitle = "Rapport";
                lastText = r.out;
            });
        });
    }

    private volatile Uri lastSavedUri;

    private Uri writeDownload(String name, String content) throws Exception {
        ContentValues v = new ContentValues();
        v.put(MediaStore.Downloads.DISPLAY_NAME, name);
        v.put(MediaStore.Downloads.MIME_TYPE, "text/plain");
        v.put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS);
        Uri uri = getContentResolver().insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, v);
        if (uri == null) {
            throw new IllegalStateException("kon bestand niet aanmaken");
        }
        try (OutputStream os = getContentResolver().openOutputStream(uri)) {
            if (os == null) {
                throw new IllegalStateException("kon bestand niet openen");
            }
            os.write(content.getBytes(StandardCharsets.UTF_8));
        }
        return uri;
    }

    private void copy() {
        if (lastText.isEmpty()) {
            toast("Er is nog niets om te kopiëren");
            return;
        }
        String t = lastText.length() > 500_000 ? lastText.substring(0, 500_000) : lastText;
        ((ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE))
                .setPrimaryClip(ClipData.newPlainText("Audio Diag", t));
        toast("Gekopieerd");
    }

    private void share() {
        if (lastText.isEmpty()) {
            toast("Er is nog niets om te delen");
            return;
        }
        Intent i = new Intent(Intent.ACTION_SEND).setType("text/plain");
        if ("Rapport".equals(lastTitle) && lastSavedUri != null) {
            i.putExtra(Intent.EXTRA_STREAM, lastSavedUri).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        } else {
            i.putExtra(Intent.EXTRA_TEXT, lastText.length() > 200_000 ? lastText.substring(0, 200_000) : lastText);
        }
        startActivity(Intent.createChooser(i, "Delen"));
    }

    /* ------------------------------------------------------------- UI-hulp */

    private int dp(int v) {
        return (int) TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v, getResources().getDisplayMetrics());
    }

    private TextView text(String s, int sp, int color, boolean bold) {
        TextView t = new TextView(this);
        t.setText(s);
        t.setTextSize(sp);
        t.setTextColor(color);
        if (bold) {
            t.setTypeface(Typeface.DEFAULT_BOLD);
        }
        t.setPadding(0, dp(2), 0, dp(4));
        return t;
    }

    private Button btn(String label, View.OnClickListener l) {
        Button b = new Button(this);
        b.setText(label);
        b.setAllCaps(false);
        b.setTextColor(TEXT);
        b.setBackgroundColor(CARD);
        b.setOnClickListener(l);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, dp(48));
        lp.setMargins(dp(3), dp(3), dp(3), dp(3));
        b.setLayoutParams(lp);
        return b;
    }

    private View weight(View v) {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        lp.setMargins(dp(3), dp(3), dp(3), dp(3));
        v.setLayoutParams(lp);
        return v;
    }

    private LinearLayout row(Button a, Button b) {
        LinearLayout r = new LinearLayout(this);
        r.setOrientation(LinearLayout.HORIZONTAL);
        r.addView(weight(a));
        r.addView(weight(b));
        return r;
    }

    private EditText field(String text, String hint, boolean number) {
        EditText e = new EditText(this);
        e.setText(text);
        e.setHint(hint);
        e.setHintTextColor(MUTED);
        e.setTextColor(TEXT);
        e.setSingleLine(true);
        e.setInputType(number ? InputType.TYPE_CLASS_NUMBER : InputType.TYPE_CLASS_TEXT);
        e.setBackgroundColor(0xFF0F121A);
        e.setPadding(dp(8), dp(8), dp(8), dp(8));
        return e;
    }

    private void toast(String s) {
        Toast.makeText(this, s, Toast.LENGTH_SHORT).show();
    }

    @Override
    protected void onDestroy() {
        worker.shutdownNow();
        super.onDestroy();
    }
}
