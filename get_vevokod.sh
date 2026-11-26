
#!/usr/bin/env bash

echo "=========================================="
echo "          DEV-KEYS ELLENORZES"
echo "=========================================="
echo
echo "Add meg a keresett vevokodokat."
echo "Elvalaszto lehet: szokoz, vesszo vagy uj sor."
echo "A bevitel befejezese: CTRL+D"
echo

# Bemenet beolvasasa
INPUT=$(cat)

# Ures sorok, szokozok, tabulatorok kihagyasa
# Duplikatumok eltavolitasa
mapfile -t KEYS < <(
    printf '%s\n' "$INPUT" |
    tr ',[:space:]' '\n' |
    sed '/^[[:space:]]*$/d' |
    sort -u
)

if [[ ${#KEYS[@]} -eq 0 ]]; then
    echo "[HIBA] Nem adtal meg vevokodot!"
    exit 1
fi

# Regex minta osszeallitasa
PATTERN=$(printf '%s|' "${KEYS[@]}")
PATTERN=${PATTERN%|}

# Adatok lekerese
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

ERRORS=0

echo
echo "HIBAELLENORZES"
echo "=========================================="

for KEY in "${KEYS[@]}"; do

    COUNT=$(printf '%s\n' "$OUTPUT" |
        awk -v key="$KEY" 'index($0, key) > 0 { count++ } END { print count+0 }')

    # Csak a hibakat irjuk ki
    if (( COUNT == 0 )); then
        printf '[NEM TALALHATO] Vevokod: %s\n' "$KEY"
        ((ERRORS++))
    elif (( COUNT > 2 )); then
        printf '[FIGYELEM] Vevokod: %s - %s elofordulas (maximum 2)\n' "$KEY" "$COUNT"
        ((ERRORS++))
    fi

done

echo "=========================================="

if (( ERRORS == 0 )); then
    echo "[OK] Minden vevokod megfelelo. Nem talalhato hiba."
else
    echo "[HIBA] Osszesen $ERRORS hibas vevokod."
fi

echo "=========================================="
echo "             ELLENORZES VEGE"
echo "=========================================="
