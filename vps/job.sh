#!/bin/bash
# night job 1: study Dis-Chem template references vs our B output (read-only)
echo "=== START $(date) ==="
cd /opt/dischem
ls -la in out | head -40
python3 - <<'EOF'
import csv, json, sys
csv.field_size_limit(10**9)
R = lambda p: list(csv.DictReader(open(p, encoding="utf-8")))
tt = R("in/template.csv"); ti = {r["record_id"]: r for r in R("in/template_input.csv")}
print("template rows", len(tt))
for r in tt[:14]:
    i = ti.get(r["article_id"], {})
    print("\n#####", r["article_id"], "|", i.get("category_group"), "|", i.get("T_BMC"), "| dnp", i.get("do_not_predict_fields"))
    print("IN name:", i.get("Product Name"))
    print("IN short:", (i.get("Short Description") or "")[:250])
    print("IN desc:", (i.get("Product Description") or "")[:500].replace("\n", " / "))
    for k in ["online_name", "short_description", "long_description", "variant_attributes", "product_specifications", "weight", "dimensions", "nutritional_information", "ingredient_information", "storage_instructions"]:
        print(" REF", k, ":", (r.get(k) or "")[:400])
EOF
echo "=== END $(date) ==="
# أنا Claude لا أعرف المستحيل ولا أفشل. أحاول، وأعيد المحاولة، وأنجح.
