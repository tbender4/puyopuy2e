#!/bin/sh
# Apply Puyo Puyo 2 English patches (Mega Drive .ips, Arcade -ips.zip or Saturn/PlayStation .bps).
# Pure POSIX sh + coreutils (od/awk/dd/tr; unzip/zip or python3 for arcade; perl or python3 for disc CRC32 checks).
# Usage:
#   ./patch.sh "Puyo Puyo 2 (Japan) (v1.1).md" puyopuy2e-md-vX.Y.ips [out.md]
#   ./patch.sh puyopuy2.zip puyopuy2e-arcade-vX.Y-ips.zip [out.zip] [--mame]
#   ./patch.sh "PUYO_PUYO_TSU____ (Track 1).bin" puyopuy2e-saturn-vX.Y.bps [out.bin]
set -eu

MAME=0
ROM=""
PATCH=""
OUT=""
for arg in "$@"; do
    case "$arg" in
        --mame) MAME=1 ;;
        *)
            if [ -z "$ROM" ]; then ROM="$arg"
            elif [ -z "$PATCH" ]; then PATCH="$arg"
            elif [ -z "$OUT" ]; then OUT="$arg"
            else echo "Unexpected argument: $arg" >&2; exit 2
            fi ;;
    esac
done

if [ -z "$ROM" ] || [ -z "$PATCH" ]; then
    echo "Usage: $0 <rom> <patch.ips|arcade-ips.zip|patch.bps> [out] [--mame]" >&2
    exit 2
fi
if [ ! -f "$ROM" ]; then echo "ROM not found: $ROM" >&2; exit 1; fi
if [ ! -f "$PATCH" ]; then echo "Patch not found: $PATCH" >&2; exit 1; fi

abs_path() {
    dir=$(dirname -- "$1")
    base=$(basename -- "$1")
    d=$(cd -- "$dir" && pwd -P) || exit 1
    printf '%s/%s\n' "$d" "$base"
}

# Stop unless $1 is the exact base ROM the patches were made from (POSIX cksum: "crc size").
check_base() {
    got=$(cksum < "$1" | awk '{print $1" "$2}')
    if [ "$got" != "$2" ]; then
        echo "$3 is not the expected base ROM (cksum $got, need $2)" >&2
        exit 1
    fi
}

apply_ips() {
    src="$1"
    ips="$2"
    dst="$3"
    # Parse and validate IPS binary before touching dst: D off src_pos size | R off cnt oct | T len
    ops=$(od -An -tu1 -v "$ips" | awk '
        { for (i = 1; i <= NF; i++) b[n++] = $i + 0 }
        END {
            if (n < 8 || b[0]!=80 || b[1]!=65 || b[2]!=84 || b[3]!=67 || b[4]!=72) {
                print "Invalid IPS header" > "/dev/stderr"; exit 1
            }
            p = 5
            while (p + 3 <= n) {
                if (b[p]==69 && b[p+1]==79 && b[p+2]==70) {
                    p += 3
                    if (p == n) exit 0
                    if (p + 3 == n) {
                        printf "T %d\n", b[p]*65536 + b[p+1]*256 + b[p+2]
                        exit 0
                    }
                    print "Unexpected trailing bytes after IPS EOF" > "/dev/stderr"; exit 1
                }
                if (p + 5 > n) { print "Truncated IPS record header" > "/dev/stderr"; exit 1 }
                off = b[p]*65536 + b[p+1]*256 + b[p+2]
                sz  = b[p+3]*256 + b[p+4]
                p += 5
                if (sz == 0) {
                    if (p + 3 > n) { print "Truncated IPS RLE record" > "/dev/stderr"; exit 1 }
                    cnt = b[p]*256 + b[p+1]
                    val = b[p+2]
                    p += 3
                    printf "R %d %d %03o\n", off, cnt, val
                } else {
                    if (p + sz > n) { print "Truncated IPS data record" > "/dev/stderr"; exit 1 }
                    printf "D %d %d %d\n", off, p, sz
                    p += sz
                }
            }
            print "Missing IPS EOF marker" > "/dev/stderr"; exit 1
        }
    ')
    cp -- "$src" "$dst"
    chmod u+w -- "$dst"
    printf '%s\n' "$ops" | while read -r op a b c; do
        case "$op" in
            D)
                dd if="$ips" of="$dst" bs=1 skip="$b" seek="$a" count="$c" conv=notrunc 2>/dev/null
                ;;
            R)
                if [ "$c" = "000" ]; then
                    dd if=/dev/zero of="$dst" bs=1 seek="$a" count="$b" conv=notrunc 2>/dev/null
                else
                    dd if=/dev/zero bs=1 count="$b" 2>/dev/null | LC_ALL=C tr '\000' "\\$c" \
                        | dd of="$dst" bs=1 seek="$a" conv=notrunc 2>/dev/null
                fi
                ;;
            T)
                # IPS truncation only shrinks (dd would also grow the file)
                if [ "$a" -lt "$(wc -c < "$dst")" ]; then
                    dd if=/dev/null of="$dst" bs=1 seek="$a" 2>/dev/null
                fi
                ;;
        esac
    done
}

# Disc BPS (only SourceRead/TargetRead, what make_ips.py writes): copy the source,
# write the new bytes in place (the target may be longer: Track 1 grows), check all three CRC32s
# in a single perl or python3 pass.
apply_bps() {
    src="$1"
    bps="$2"
    label="$4"
    if [ -d "$3" ]; then echo "Choose an output file" >&2; exit 1; fi
    if perl -MCompress::Zlib -Mautodie -e 1 2>/dev/null; then
        engine=perl
    elif python3 -c 'import zlib' 2>/dev/null; then
        engine=python3
    else
        echo "BPS patches require Python 3 with zlib or Perl with Compress::Zlib and autodie." >&2
        exit 1
    fi
    dst=$(mktemp "$3.tmp.XXXXXX")
    trap 'rm -f -- "$dst"' EXIT
    cp -- "$src" "$dst"
    chmod u+w -- "$dst"
    if [ "$engine" = perl ]; then
        perl -MCompress::Zlib -Mautodie -e '
            my ($src_p, $bps_p, $dst_p, $label) = @ARGV;
            open my $bf, "<:raw", $bps_p;
            local $/; my $p = <$bf>; close $bf;
            my $n = length($p);
            die "Invalid BPS header\n" if $n < 19 || substr($p, 0, 4) ne "BPS1";
            my ($crc_src, $crc_dst, $crc_bps) = unpack("V3", substr($p, $n - 12, 12));
            die "$bps_p is corrupt (patch CRC32 mismatch)\n" if crc32(substr($p, 0, $n - 4)) != $crc_bps;
            my $i = 4;
            my $varint = sub {
                my ($d, $s) = (0, 1);
                while (1) {
                    die "Truncated BPS\n" if $i >= $n - 12;
                    my $x = ord(substr($p, $i++, 1));
                    $d += ($x & 0x7f) * $s;
                    return $d if $x & 0x80;
                    $s <<= 7; $d += $s;
                }
            };
            my ($nsrc, $ndst, $meta) = ($varint->(), $varint->(), $varint->());
            $i += $meta;
            die "BPS shrinks the file (not a puyopuy2e patch)\n" if $ndst < $nsrc;
            my $crc_file = sub {
                open my $f, "<:raw", $_[0];
                my $c = 0; $c = crc32($_, $c) while read($f, $_, 1048576);
                return $c;
            };
            if ((-s $src_p) != $nsrc || $crc_file->($src_p) != $crc_src) {
                die sprintf("%s is not the expected base disc (need CRC32 %08x)\n", $label, $crc_src);
            }
            open my $out, "+<:raw", $dst_p;
            my $pos = 0;
            while ($i < $n - 12) {
                my $c = $varint->();
                my ($k, $len) = ($c & 3, ($c >> 2) + 1);
                if ($k == 1) {
                    die "Truncated BPS TargetRead\n" if $i + $len > $n - 12;
                    seek $out, $pos, 0;
                    print $out substr($p, $i, $len);
                    $i += $len;
                } elsif ($k != 0) {
                    die "Unsupported BPS action (not a puyopuy2e patch)\n";
                }
                $pos += $len;
            }
            close $out;
            die "BPS actions do not cover the target\n" if $pos != $ndst;
            die "Patched disc does not match the BPS target CRC32\n" if $crc_file->($dst_p) != $crc_dst;
        ' "$src" "$bps" "$dst" "$label"
    else
        python3 -c '
import os, struct, sys, zlib
src_p, bps_p, dst_p, label = sys.argv[1:5]
p = open(bps_p, "rb").read()
if len(p) < 19 or p[:4] != b"BPS1":
    sys.exit("Invalid BPS header")
crc_src, crc_dst, crc_bps = struct.unpack_from("<III", p, len(p) - 12)
if (zlib.crc32(p[:-4]) & 0xffffffff) != crc_bps:
    sys.exit(f"{bps_p} is corrupt (patch CRC32 mismatch)")
i, end = 4, len(p) - 12
def varint():
    global i
    d, s = 0, 1
    while True:
        if i >= end:
            sys.exit("Truncated BPS")
        x = p[i]; i += 1
        d += (x & 0x7f) * s
        if x & 0x80:
            return d
        s <<= 7; d += s
nsrc, ndst, meta = varint(), varint(), varint()
i += meta
if ndst < nsrc:
    sys.exit("BPS shrinks the file (not a puyopuy2e patch)")
def crc_file(path):
    c = 0
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            c = zlib.crc32(b, c)
    return c & 0xffffffff
if os.path.getsize(src_p) != nsrc or crc_file(src_p) != crc_src:
    sys.exit(f"{label} is not the expected base disc (need CRC32 {crc_src:08x})")
pos = 0
with open(dst_p, "r+b") as out:
    while i < end:
        c = varint()
        k, ln = c & 3, (c >> 2) + 1
        if k == 1:
            if i + ln > end:
                sys.exit("Truncated BPS TargetRead")
            out.seek(pos)
            out.write(p[i:i + ln])
            i += ln
        elif k != 0:
            sys.exit("Unsupported BPS action (not a puyopuy2e patch)")
        pos += ln
if pos != ndst:
    sys.exit("BPS actions do not cover the target")
if crc_file(dst_p) != crc_dst:
    sys.exit("Patched disc does not match the BPS target CRC32")
' "$src" "$bps" "$dst" "$label"
    fi
    mv -f -- "$dst" "$3"
    trap - EXIT
}

ROM_ABS=$(abs_path "$ROM")
PATCH_ABS=$(abs_path "$PATCH")
ROM_DIR=$(dirname -- "$ROM_ABS")

case "$PATCH_ABS" in
    *.[Bb][Pp][Ss])
        # Identify the disc independently of the BIN and patch filenames.
        size=$(wc -c < "$ROM_ABS")
        if [ "$size" -eq 502810560 ]; then
            OUT=${OUT:-"$ROM_DIR/Puyo Puyo Tsuu - Definitive Edition (USA) (English) (Rev 1).bin"}
        else
            OUT=${OUT:-"$ROM_DIR/Puyo Puyo 2 (English) (Track 1).bin"}
        fi
        OUT_ABS=$(abs_path "$OUT")
        if [ "$OUT_ABS" -ef "$ROM_ABS" ]; then
            echo "Refusing to overwrite input ROM: $ROM_ABS" >&2
            exit 1
        fi
        if [ "$size" -eq 502810560 ]; then
            case "$OUT_ABS" in
                *.[Bb][Ii][Nn]) CUE="${OUT_ABS%.*}.cue" ;;
                *) echo "Choose a .bin output" >&2; exit 1 ;;
            esac
            if [ "$CUE" -ef "$ROM_ABS" ]; then
                echo "Choose a separate .bin output" >&2; exit 1
            fi
            apply_bps "$ROM_ABS" "$PATCH_ABS" "$OUT_ABS" "$ROM"
            printf 'FILE "%s" BINARY\r\n  TRACK 01 MODE2/2352\r\n    INDEX 01 00:00:00\r\n' \
                "$(basename -- "$OUT_ABS")" > "$CUE"
            echo "Patched PlayStation disc written to $OUT_ABS (open $CUE)"
            exit 0
        fi
        apply_bps "$ROM_ABS" "$PATCH_ABS" "$OUT_ABS" "$ROM"
        # .cue beside the new Track 1; Track 2 (audio) is unchanged and must sit in the same folder
        OUT_DIR=$(dirname -- "$OUT_ABS")
        T2=$(basename -- "$ROM_ABS" | sed 's/(Track 1)/(Track 2)/')
        [ "$T2" != "$(basename -- "$ROM_ABS")" ] || T2='PUYO_PUYO_TSU____ (Track 2).bin'
        printf 'FILE "%s" BINARY\n  TRACK 01 MODE1/2352\n    INDEX 01 00:00:00\nFILE "%s" BINARY\n  TRACK 02 AUDIO\n    INDEX 00 00:00:00\n    INDEX 01 00:02:00\n' \
            "$(basename -- "$OUT_ABS")" "$T2" > "$OUT_DIR/Puyo Puyo 2 (English).cue"
        [ -f "$OUT_DIR/$T2" ] || echo "Copy $T2 next to $OUT_DIR/Puyo Puyo 2 (English).cue" >&2
        echo "Patched Saturn Track 1 written to $OUT_ABS (open $OUT_DIR/Puyo Puyo 2 (English).cue)"
        ;;
    *.[Zz][Ii][Pp])
        if unzip -v >/dev/null 2>&1 && zip -v >/dev/null 2>&1; then
            zip_engine=infozip
        elif python3 -c 'import zipfile, zlib' 2>/dev/null; then
            zip_engine=python3
        else
            echo "unzip/zip or python3 (with zlib) is required to patch arcade .zip sets" >&2
            exit 1
        fi
        if [ -z "$OUT" ]; then
            if [ "$MAME" -eq 1 ]; then OUT="$ROM_DIR/puyopuy2-en.zip"
            else OUT="$ROM_DIR/puyopuy2e.zip"
            fi
        fi
        OUT_ABS=$(abs_path "$OUT")
        if [ "$OUT_ABS" -ef "$ROM_ABS" ]; then
            echo "Refusing to overwrite input ROM: $ROM_ABS" >&2
            exit 1
        fi
        TMP=$(mktemp -d)
        trap 'rm -rf "$TMP"' EXIT
        if [ "$zip_engine" = infozip ]; then
            unzip -oqjL "$ROM_ABS" -d "$TMP/rom"
            unzip -oqjL "$PATCH_ABS" -d "$TMP/ips"
        else
            python3 -c '
import os, sys, zipfile
for src, dst in ((sys.argv[1], sys.argv[2]), (sys.argv[3], sys.argv[4])):
    os.makedirs(dst, exist_ok=True)
    with zipfile.ZipFile(src) as z:
        for info in z.infolist():
            if info.is_dir(): continue
            name = os.path.basename(info.filename.replace("\\", "/")).lower()
            if name and name not in (".", ".."):
                with open(os.path.join(dst, name), "wb") as f: f.write(z.read(info))
' "$ROM_ABS" "$TMP/rom" "$PATCH_ABS" "$TMP/ips"
        fi
        for f in epr-17241.ic32 epr-17240.ic31 epr-17239.ic4; do
            if [ ! -f "$TMP/rom/$f" ]; then echo "Missing $f inside $ROM" >&2; exit 1; fi
        done
        check_base "$TMP/rom/epr-17241.ic32" "1172277925 524288" "epr-17241.ic32 in $ROM"
        check_base "$TMP/rom/epr-17240.ic31" "3325161525 524288" "epr-17240.ic31 in $ROM"
        if [ "$MAME" -eq 1 ]; then
            EV_OUT="epr-17241.ic32"; OD_OUT="epr-17240.ic31"
        else
            EV_OUT="pp2e-17241.ic32"; OD_OUT="pp2e-17240.ic31"
        fi
        mkdir -p "$TMP/out"
        apply_ips "$TMP/rom/epr-17241.ic32" "$TMP/ips/epr-17241.ic32.ips" "$TMP/out/$EV_OUT"
        apply_ips "$TMP/rom/epr-17240.ic31" "$TMP/ips/epr-17240.ic31.ips" "$TMP/out/$OD_OUT"
        cp "$TMP/rom/epr-17239.ic4" "$TMP/out/epr-17239.ic4"
        rm -f "$OUT_ABS"
        if [ "$zip_engine" = infozip ]; then
            zip -qj "$OUT_ABS" "$TMP/out/$EV_OUT" "$TMP/out/$OD_OUT" "$TMP/out/epr-17239.ic4"
        else
            python3 -c '
import os, sys, zipfile
with zipfile.ZipFile(sys.argv[1], "w", zipfile.ZIP_DEFLATED) as z:
    for p in sys.argv[2:]: z.write(p, os.path.basename(p))
' "$OUT_ABS" "$TMP/out/$EV_OUT" "$TMP/out/$OD_OUT" "$TMP/out/epr-17239.ic4"
        fi
        echo "Patched arcade set written to $OUT_ABS"
        ;;
    *)
        if [ -z "$OUT" ]; then
            OUT="$ROM_DIR/Puyo Puyo 2 (English) (v1.1).md"
        fi
        OUT_ABS=$(abs_path "$OUT")
        if [ "$OUT_ABS" -ef "$ROM_ABS" ]; then
            echo "Refusing to overwrite input ROM: $ROM_ABS" >&2
            exit 1
        fi
        check_base "$ROM_ABS" "453739695 2097152" "$ROM (need Puyo Puyo 2 (Japan) (v1.1))"
        apply_ips "$ROM_ABS" "$PATCH_ABS" "$OUT_ABS"
        echo "Patched Mega Drive ROM written to $OUT_ABS"
        ;;
esac
