#!/bin/bash
# render.sh PYTHON MODELS PLATES wide|phone scale samples parallel [last stride]: every shot fills in gradually (every 32nd frame, then 16th, ... then all), and a restart carries on where it stopped
PY=$1; M=$2; O=$3; F=$4; SC=$5; N=$6; J=$7; LAST=${8:-1}; cd "$(dirname "$0")"
for st in ${STEPS:-32 16 8 1}; do [ $st -lt $LAST ] && break
  [ $st = 1 ] && parts="0:254:1 230:499:1 440:600:1 600:710:1 620:800:1 800:910:1 840:1110:1 1060:1210:1 1211:1340:1" || parts="0:1434:$st"
  for k in 0 1 2 3 4 5; do for p in $parts; do echo "$k $p"; done; done
done | xargs -P "$J" -L 1 sh -c 'nice "$0" world.py "$1" "$2" "$3" "$4" "$5" "$6" "$7" 2>&1 | grep -E "FRAME|rror"' "$PY" "$M" "$O" "$F" "$SC" "$N"
