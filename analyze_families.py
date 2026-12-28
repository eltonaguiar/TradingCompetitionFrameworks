import json

data = json.load(open(r'C:\Users\zerou\coms_scratch\mergecheck\family_results_v2.json'))

print("Family analysis - checking DSR>=0.95 and PBO<=0.05 gates:")
print("=" * 100)

failing_dsrpbo = []
failing_dsrn = []
failing_pbo = []
failing_ngate = []

for f in data:
    family_id = f['family_id']
    dsr_gate = f['gates'].get('DSR(N) >= 0.95', 'N/A')
    pbo_gate = f['gates'].get('PBO <= 0.05', 'N/A')
    n_gate = f['gates'].get('n>=100 (n>=60 interim for slow classes)', 'N/A')
    verdict = f['verdict']
    
    dsr_pass = dsr_gate == True
    pbo_pass = pbo_gate == True
    n_pass = n_gate == True
    
    status = "FAIL DSR/PBO" if not (dsr_pass and pbo_pass) else ""
    status2 = "FAIL n>=100" if not n_pass else ""
    
    print(f"  {family_id}: DSR={dsr_gate}, PBO={pbo_gate}, n>=100={n_gate}, verdict={verdict} {status} {status2}")
    
    if not dsr_pass and not pbo_pass:
        failing_dsrpbo.append(family_id)
    if not dsr_pass:
        failing_dsrn.append(family_id)
    if not pbo_pass:
        failing_pbo.append(family_id)
    if not n_pass:
        failing_ngate.append(family_id)

print("\n\n=== Families failing DSR>=0.95 AND PBO<=0.05 ===")
for fid in failing_dsrpbo:
    print(f"  {fid}")

print("\n=== Families failing DSR>=0.95 ===")
for fid in failing_dsrn:
    print(f"  {fid}")

print("\n=== Families failing PBO<=0.05 ===")
for fid in failing_pbo:
    print(f"  {fid}")

print("\n=== Families failing n>=100 ===")
for fid in failing_ngate:
    print(f"  {fid}")