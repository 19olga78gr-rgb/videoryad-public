#!/bin/bash
# ПОДНЯТЬ ВИТРИНУ АРСЕНАЛА. Запускается по просьбе пользователя
# («подними арсенал», «покажи, что у нас есть»), живёт до Ctrl+C.
#
#   bash ~/.claude/skills/news-video/fullcycle/arsenal/arsenal.sh [порт]
#
# Две копии, равноправные: мастер в скилле и зеркало на D:. Берём ту,
# что на месте — так витрина переживает и чистку ~/projects, и
# пересборку WSL.
set -u
PORT="${1:-8760}"

MASTER="$HOME/.claude/skills/news-video/fullcycle/arsenal"
MIRROR="/mnt/d/YouTube/НОВОСТИ/CLAUDE CODE/02_ВИТРИНА-АРСЕНАЛА"

pick() {
    for d in "$MASTER" "$MIRROR"; do
        [ -f "$d/catalog.json" ] && [ -d "$d/elements" ] && { echo "$d"; return; }
    done
    return 1
}

SRC="$(pick)" || {
    echo "АРСЕНАЛ НЕ НАЙДЕН. Проверенные места:"
    echo "  $MASTER"
    echo "  $MIRROR"
    exit 1
}

# если живы обе копии и они разошлись — досинхронизируем свежую в старую
if [ -d "$MASTER/elements" ] && [ -d "$MIRROR/elements" ]; then
    NM=$(find "$MASTER/elements" -type f | wc -l)
    NR=$(find "$MIRROR/elements" -type f | wc -l)
    if [ "$NM" -gt "$NR" ]; then
        echo "синхронизирую зеркало на D: ($NR → $NM файлов)"
        cp -r "$MASTER"/* "$MIRROR/" 2>/dev/null
    elif [ "$NR" -gt "$NM" ]; then
        echo "синхронизирую мастер из зеркала ($NM → $NR файлов)"
        cp -r "$MIRROR"/* "$MASTER/" 2>/dev/null
    fi
fi

echo "источник: $SRC"
cd "$SRC" || exit 1
exec python3 "$SRC/showcase2.py" "$PORT"
