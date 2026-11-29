package com.renderyesterday.audiodiag;

import java.util.regex.Pattern;

/**
 * De shell-scripts achter de knoppen. Allemaal alleen-lezen, behalve {@link #RESTART}.
 * Dit is een reconstructie op basis van standaard Android-audiotools (tinymix, dumpsys,
 * /proc/asound), niet de originele NLSound-scripts.
 */
final class Commands {

    private Commands() {
    }

    /** Zoekt een tinymix-binary: eerst in PATH, daarna in geïnstalleerde root-modules. */
    private static final String FIND_TINYMIX = """
            TM=$(command -v tinymix 2>/dev/null)
            [ -z "$TM" ] && TM=$(command -v tinymix_ext 2>/dev/null)
            [ -z "$TM" ] && TM=$(find /data/adb/modules -maxdepth 6 -type f -name 'tinymix*' 2>/dev/null | head -n 1)
            echo "tinymix-binary: ${TM:-NIET GEVONDEN}"
            """;

    static final String BIT_PERFECT = """
            echo "== ALSA-kaarten (/proc/asound/cards)"
            cat /proc/asound/cards 2>&1
            echo
            echo "== PCM-streams: hw_params (toont formaat en samplerate zolang er iets speelt; 'closed' = niets actief)"
            FOUND=0
            for f in /proc/asound/card*/pcm*/sub*/hw_params; do
              [ -e "$f" ] || continue
              FOUND=1
              echo "--- $f"
              cat "$f" 2>&1
            done
            [ "$FOUND" = 0 ] && echo "(geen hw_params gevonden of geen leesrechten)"
            echo
            echo "== AudioFlinger: output threads (formaat, samplerate, flags)"
            dumpsys media.audio_flinger 2>&1 | grep -iE "Output thread|Sample rate|HAL format|Format:|Standby|Processing|Direct|Output flags|Device" | head -n 120
            """;

    static final String BLUETOOTH = """
            echo "== Bluetooth / A2DP (dumpsys bluetooth_manager)"
            dumpsys bluetooth_manager 2>&1 | grep -iE "codec|a2dp|ldac|aptx|aac|sbc|lhdc|lc3|sample rate|bits per sample|bitrate|channel mode|active device|connected" | head -n 150
            echo
            echo "== Systeemproperties (bluetooth)"
            getprop 2>/dev/null | grep -iE "bluetooth|a2dp"
            """;

    static final String EFFECTS = """
            echo "== AudioFlinger: effecten (vanaf eerste 'Effect'-regel)"
            dumpsys media.audio_flinger 2>&1 | awk '/[Ee]ffect/ {p=1} p' | head -n 200
            echo
            echo "== AudioPolicy: effecten"
            dumpsys media.audio_policy 2>&1 | grep -iE "effect" | head -n 80
            """;

    static final String FULL_DUMP = FIND_TINYMIX + """
            echo
            echo "== Root-modules"
            ls /data/adb/modules 2>&1
            cat /data/adb/modules/*/module.prop 2>/dev/null | grep -E "^(id|name|version)="
            echo
            echo "== tinymix (alle controls)"
            if [ -n "$TM" ]; then "$TM" contents 2>&1 || "$TM" 2>&1; else echo "geen tinymix beschikbaar"; fi
            echo
            echo "== AudioFlinger (eerste 600 regels)"
            dumpsys media.audio_flinger 2>&1 | head -n 600
            echo
            echo "== Audio-properties"
            getprop 2>/dev/null | grep -iE "audio|aaudio|tunnel|a2dp|offload"
            """;

    static final String RESTART = """
            echo "Audioserver herstarten..."
            setprop ctl.restart audioserver 2>&1
            sleep 2
            P=$(pidof audioserver 2>/dev/null)
            [ -n "$P" ] && echo "audioserver draait weer (pid $P)" || echo "audioserver niet gevonden; controleer of het geluid terugkomt of herstart het toestel"
            """;

    private static final Pattern NUMERIC = Pattern.compile("[0-9]{1,5}");
    private static final Pattern NAME = Pattern.compile("[A-Za-z0-9 _.:/\\-]{1,80}");

    /** Geeft null terug als de invoer niet veilig is (voorkomt shell-injectie). */
    static String tinymixGet(String idOrName) {
        if (idOrName == null) {
            return null;
        }
        String v = idOrName.trim();
        String arg;
        if (NUMERIC.matcher(v).matches()) {
            arg = v;
        } else if (NAME.matcher(v).matches()) {
            arg = "'" + v + "'";
        } else {
            return null;
        }
        return FIND_TINYMIX + """
                if [ -z "$TM" ]; then echo "Geen tinymix gevonden. Zet NLSound/een tinymix-module aan of installeer tinymix."; exit 3; fi
                echo
                echo "--- tinymix get %1$s"
                "$TM" get %1$s 2>&1
                echo
                echo "--- tinymix %1$s (oudere syntaxis)"
                "$TM" %1$s 2>&1
                """.formatted(arg);
    }

    static final String TINYMIX_LIST = FIND_TINYMIX + """
            if [ -z "$TM" ]; then echo "Geen tinymix gevonden."; exit 3; fi
            echo
            "$TM" contents 2>&1 || "$TM" 2>&1
            """;
}
