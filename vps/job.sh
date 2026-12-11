#!/bin/bash
# job 11: clean sub_C/E/F of do_not_predict fields (Sol's clean_submission.py), no LLM
echo "=== START $(date) ==="
cd /opt/dischem/in || exit 1
echo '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' | base64 -d | gunzip > clean_submission.py
python3 -m py_compile clean_submission.py && echo COMPILE_OK
ls -la /opt/dischem/out/sub_*.csv
for s in C E F; do
  rm -f /opt/dischem/out/sub_${s}_clean.csv
  echo "--- sub_$s"
  python3 clean_submission.py --submission /opt/dischem/out/sub_$s.csv --test /opt/dischem/in/Test_Masked.csv --out /opt/dischem/out/sub_${s}_clean.csv
done
python3 - <<'PY'
import csv,json,collections
r=list(csv.DictReader(open('/opt/dischem/in/Test_Masked.csv',encoding='utf-8-sig')))
c=collections.Counter(f for x in r for f in json.loads(x['do_not_predict_fields'] or '[]'))
print('forbidden field counts:',dict(c),'rows',len(r))
PY
ls -la /opt/dischem/out/*_clean.csv
echo "=== END $(date) ==="
