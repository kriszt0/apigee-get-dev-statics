
#!/usr/bin/env bash

KEYS=("00208231" "00208235" "00208244")

echo "=========================================="
echo "          DEV-KEYS ELLENORZES"
echo "=========================================="

# Eredeti parancs végrehajtása
OUTPUT=$(./get_dev-keys.sh | grep -E '00208231|00208235|00208244' | sort)
PIPE_STATUS=("${PIPESTATUS[@]}")

# Hibakezelés
if [[ ${PIPE_STATUS[0]} -ne 0 ]]; then
    echo "[HIBA] A get_dev-keys.sh futtatása sikertelen!"
    exit 1
fi

if [[ ${PIPE_STATUS[1]} -gt 1 ]]; then
    echo "[HIBA] A grep futtatása sikertelen!"
    exit 1
fi

echo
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
