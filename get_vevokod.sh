
#!/usr/bin/env bash

echo "=========================================="
echo "          DEV-KEYS ELLENORZES"
echo "=========================================="
echo
echo "Add meg a keresett vevokodokat."
echo "Elvalaszto lehet: szokoz, vesszo vagy uj sor."
echo "A bevitel befejezese: CTRL+D"
echo

# Bemenet beolvasasa, akar tobb sorban
INPUT=$(cat)

# Bemenet normalizalasa:
# vesszo es whitespace egysegesitese
# duplikatumok eltavolitasa
mapfile -t KEYS < <(
    printf '%s\n' "$INPUT" |
    tr ',[:space:]' '\n' |
    sed '/^$/d' |
    sort -u
)

if [[ ${#KEYS[@]} -eq 0 ]]; then
    echo "[HIBA] Nem adtal meg vevokodot!"
    exit 1
fi

echo
echo "[INFO] Keresett vevokodok:"
printf '  %s\n' "${KEYS[@]}"
echo

# Regex minta osszeallitasa
PATTERN=$(printf '%s|' "${KEYS[@]}")
PATTERN=${PATTERN%|}

# Eredeti parancs futtatasa
OUTPUT=$(./get_dev-keys.sh | grep -E "$PATTERN" | sort)
PIPE_STATUS=("${PIPESTATUS[@]}")

if [[ ${PIPE_STATUS[0]} -ne 0 ]]; then
    echo "[HIBA] A get_dev-keys.sh futtatasa sikertelen!"
    exit 1
fi

if [[ ${PIPE_STATUS[1]} -gt 1 ]]; then
    echo "[HIBA] A grep futtatasa sikertelen!"
    exit 1
fi

echo "Talalatok:"
echo "------------------------------------------"

if [[ -n "$OUTPUT" ]]; then
    printf '%s\n' "$OUTPUT"
else
    echo "Nem talalhato egyetlen keresett vevokod sem."
fi

echo
echo "Reszletes ellenorzes:"
echo "------------------------------------------"

for KEY in "${KEYS[@]}"; do

    COUNT=$(printf '%s\n' "$OUTPUT" |
        awk -v key="$KEY" 'index($0, key) > 0 { count++ } END { print count+0 }')

    printf "\nVevokod: %s\n" "$KEY"
    printf "Előfordulasok: %s\n" "$COUNT"

    if (( COUNT == 0 )); then
        echo "[NEM TALALHATO]"
    elif (( COUNT > 2 )); then
        echo "[FIGYELEM] 2-nel tobbszor szerepel!"
    else
        echo "[OK] Megfelelo elofordulas."
    fi

done

echo
echo "=========================================="
echo "             ELLENORZES VEGE"
echo "=========================================="
