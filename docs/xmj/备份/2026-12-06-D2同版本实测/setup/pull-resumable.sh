#!/usr/bin/env bash
set -euo pipefail
url=$1; size=$2; sum=$3; piece=$4; folder=$5; output=$6; workers=$7
mkdir -p "$folder"
export url size piece folder
seq 0 "$(((size-1)/piece))" | xargs -P "$workers" -n 1 bash -c '
 set -euo pipefail
 index=$1; file=$folder/$(printf "%02d" "$index").part
 start=$((index*piece)); end=$(((index+1)*piece-1))
 if ((end>=size)); then end=$((size-1)); fi
 length=$((end-start+1))
 touch "$file"
 for attempt in $(seq 1 18); do
  current=$(stat -c %s "$file")
  if ((current==length)); then exit 0; fi
  if ((current>length)); then exit 42; fi
  rm -f "$file.incoming"
  status=$(curl -sSL --max-time 70 --range "$((start+current))-$end" "$url" -o "$file.incoming" -w "%{http_code}" || :)
  if [[ $status == 206 && -s "$file.incoming" ]]; then
    count=$(stat -c %s "$file.incoming")
    if ((count+current <= length)); then cat "$file.incoming" >> "$file"; fi
  fi
 done
 exit 43
' _
cat "$folder"/[0-9][0-9].part > "$output"
printf '%s  %s\n' "$sum" "$output" | sha256sum -c
