#!/bin/bash
# Download the normal clips of UCF-Crime from a public Hugging Face mirror (research data: evaluation only, do not redistribute)
set -u
OUT=$HOME/data/raw/ucf_normal; mkdir -p $OUT; cd $OUT
R=shahadalll/UCF-crime-binary
for split in test train; do
  curl -s "https://huggingface.co/api/datasets/$R/tree/main/data/$split/normal" | python3 -c "
import sys,json
for x in json.load(sys.stdin):
    if x['path'].endswith('.mp4'): print(x['path'])" > list_$split.txt
done
cat list_test.txt list_train.txt > list_all.txt
wc -l list_all.txt
cat list_all.txt | xargs -P 4 -I{} sh -c 'f=$(basename {}); [ -s "$f" ] || curl -sL --retry 3 -o "$f" "https://huggingface.co/datasets/'$R'/resolve/main/{}"'
echo DOWNLOAD_DONE; ls | wc -l; du -sh .
