"""Generate the example notebooks (run: python notebooks/build_notebooks.py). Requires nbformat."""
from pathlib import Path

import nbformat as nbf

HERE = Path(__file__).resolve().parent
RAW = "https://raw.githubusercontent.com/jiw3026/medtrace/main"
INSTALL = ("import importlib.util, subprocess, sys\n"
           "if importlib.util.find_spec('medtrace') is None:  # Colab / fresh environment\n"
           "    subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'medtrace'], check=True)\n"
           "import medtrace\nprint('medtrace', medtrace.__version__)")


def nb(cells):
    n = nbf.v4.new_notebook()
    n.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
    n.cells = [nbf.v4.new_markdown_cell(c[1]) if c[0] == "md" else nbf.v4.new_code_cell(c[1]) for c in cells]
    return n


quick = nb([
    ("md", "# MedTrace quickstart\n\nVerify AI-generated clinical statements against structured lab records — offline, "
           "no GPU, no API key. All data here are synthetic.\n\n"
           "[Open in Colab](https://colab.research.google.com/github/jiw3026/medtrace/blob/main/notebooks/01_quickstart.ipynb)"),
    ("code", INSTALL),
    ("md", "## 1. The bundled synthetic example (14 claims)"),
    ("code", "from medtrace import Auditor, load_example\n\nreport = Auditor().verify(**load_example())\n"
             "text = report.summary()"),
    ("md", "Every result explains itself: the deciding rule, the records used (with source and times) and the records "
           "that were excluded and why."),
    ("code", "r = report['c6']   # 'Lactate is 2.4 mmol/L' - the result was reported after the answer time\n"
             "print(r.status.value, '|', r.rule)\nprint(r.reason)\nprint('flags:', r.flags)\n"
             "for e in r.evidence_used:\n    print(' used:', e['record_id'], e['value'], e['unit'], 'measured', "
             "e['measured_at'], 'reported', e['available_at'])"),
    ("md", "## 2. Your own data\n\nRecords and claims are plain dicts (or JSON/CSV files, or pandas DataFrames)."),
    ("code", "records = [\n"
             "    {'record_id': 'lab-1', 'patient_id': 'P9', 'concept': 'creatinine', 'value': '1.1', 'unit': 'mg/dL',\n"
             "     'measured_at': '2026-02-01T06:00:00Z', 'available_at': '2026-02-01T07:00:00Z'},\n"
             "    {'record_id': 'lab-2', 'patient_id': 'P9', 'concept': 'creatinine', 'value': '2.4', 'unit': 'mg/dL',\n"
             "     'measured_at': '2026-02-02T06:00:00Z', 'available_at': '2026-02-02T07:10:00Z'},\n"
             "]\n"
             "claims = [\n"
             "    'Creatinine is 2.4 mg/dL',                                   # short text (limited parser)\n"
             "    {'concept': 'creatinine', 'value': '212', 'unit': 'umol/L'},  # structured, other unit\n"
             "    {'kind': 'trend', 'concept': 'creatinine', 'direction': 'increasing'},\n"
             "    'Creatinine has improved',                                    # vague -> NOT_VERIFIABLE\n"
             "]\n"
             "rep = Auditor().verify(claims, records, patient_id='P9', as_of='2026-02-02T09:00:00Z')\n"
             "for r in rep:\n    print(f'{r.status.value:22s} {r.claim.get(\"text\") or r.claim}')"),
    ("md", "## 3. Reports"),
    ("code", "rep.to_json('report.json'); rep.to_html('report.html'); rep.to_csv('report.csv')\n"
             "import os; print({f: os.path.getsize(f) for f in ['report.json', 'report.html', 'report.csv']})"),
    ("md", "In Colab, open `report.html` from the file browser. Next: `02_mimic_demo.ipynb` (real EHR structure) and "
           "`03_audit_llm_outputs.ipynb` (checking an LLM's answers)."),
])

mimic = nb([
    ("md", "# MedTrace on the MIMIC-IV Clinical Database Demo\n\n"
           "The [MIMIC-IV demo v2.2](https://physionet.org/content/mimic-iv-demo/2.2/) is an open-access subset of "
           "100 de-identified patients (no credentialing needed). This notebook loads `labevents` + `d_labitems`, "
           "maps them to MedTrace's schema, measures how much of the data MedTrace can use, and verifies claims "
           "built from real records.\n\n**Do not upload results that contain record-level data to public places.** "
           "If the demo cannot be downloaded, the notebook falls back to a small *synthetic* file with the same "
           "layout so that the code still runs (numbers are then not meaningful)."),
    ("code", INSTALL),
    ("code", "import gzip, csv, os, subprocess, sys, urllib.request\nfrom pathlib import Path\n\n"
             "DATA = Path(os.environ.get('MIMIC_DEMO_DIR', 'mimic-iv-demo-2.2'))\n"
             "BASE = 'https://physionet.org/files/mimic-iv-demo/2.2/hosp/'\n"
             "SYNTHETIC = False\n"
             "try:\n"
             "    (DATA / 'hosp').mkdir(parents=True, exist_ok=True)\n"
             "    for f in ('labevents.csv.gz', 'd_labitems.csv.gz'):\n"
             "        if not (DATA / 'hosp' / f).exists():\n"
             "            urllib.request.urlretrieve(BASE + f, DATA / 'hosp' / f)\n"
             "except Exception as exc:\n"
             "    print('Download failed (', exc, ') - using a SYNTHETIC file with the MIMIC layout instead')\n"
             "    SYNTHETIC = True\n"
             "    import random\n"
             "    from datetime import datetime, timedelta\n"
             "    DATA = Path('synthetic_mimic'); (DATA / 'hosp').mkdir(parents=True, exist_ok=True)\n"
             "    items = [('50971','Potassium','Blood','mEq/L',4.2,0.6,1), ('50912','Creatinine','Blood','mg/dL',1.1,0.5,1),\n"
             "             ('50931','Glucose','Blood','mg/dL',120,35,0), ('51478','Glucose','Urine','mg/dL',20,30,0),\n"
             "             ('50893','Calcium, Total','Blood','mg/dL',8.9,0.6,1)]\n"
             "    with gzip.open(DATA/'hosp'/'d_labitems.csv.gz','wt',newline='') as fh:\n"
             "        w = csv.writer(fh); w.writerow(['itemid','label','fluid','category'])\n"
             "        for i in items: w.writerow([i[0], i[1], i[2], 'Chemistry'])\n"
             "    rnd = random.Random(1); rid = 1\n"
             "    with gzip.open(DATA/'hosp'/'labevents.csv.gz','wt',newline='') as fh:\n"
             "        w = csv.writer(fh); w.writerow(['labevent_id','subject_id','hadm_id','itemid','charttime','storetime','value','valuenum','valueuom'])\n"
             "        for p in range(20):\n"
             "            t = datetime(2150,1,1) + timedelta(days=30*p)\n"
             "            for k in range(6):\n"
             "                t += timedelta(hours=8)\n"
             "                for it in items:\n"
             "                    v = f'{max(0, rnd.gauss(it[4], it[5])):.{it[6]}f}'\n"
             "                    w.writerow([rid, 1000+p, 2000+p, it[0], t.strftime('%Y-%m-%d %H:%M:%S'), (t+timedelta(minutes=90)).strftime('%Y-%m-%d %H:%M:%S'), v, v, it[3]]); rid += 1\n"
             "print('data dir:', DATA, '| synthetic fallback:', SYNTHETIC)"),
    ("md", "## 1. Load and map to the common schema\n\nThe specimen (fluid) is encoded in the concept name, so urine "
           "glucose is never compared with blood glucose."),
    ("code", "from medtrace import Auditor, MIMIC_IV_LABEVENTS_FIELD_MAP\n\n"
             "def rows(name):\n    with gzip.open(DATA / 'hosp' / name, 'rt', newline='') as fh:\n        yield from csv.DictReader(fh)\n\n"
             "items = {r['itemid']: r for r in rows('d_labitems.csv.gz')}\nevidence = []\n"
             "for r in rows('labevents.csv.gz'):\n"
             "    it = items.get(r['itemid'], {})\n"
             "    r['label'] = it.get('label', '') if it.get('fluid') == 'Blood' else f\"{it.get('label', '')} [{it.get('fluid', '?')}]\"\n"
             "    rec = {MIMIC_IV_LABEVENTS_FIELD_MAP.get(k, k): v for k, v in r.items() if k != 'value'}\n"
             "    rec['source_value'] = r.get('value')\n    evidence.append(rec)\n\n"
             "auditor = Auditor(assume_timezone='UTC')   # MIMIC times have no offset\n"
             "index = auditor.index(evidence)           # validate + index once\n"
             "print(len(index), 'records,', len(index.patients), 'patients')\n"
             "print('data issues:', index.issues(limit=0)['counts'])"),
    ("md", "## 2. What fraction can MedTrace use?"),
    ("code", "from collections import Counter\n"
             "reg = Counter(); unreg = Counter(); usable = 0\n"
             "for r in index.records:\n"
             "    ok = r.concept is not None and not r.concept.id.startswith('custom:')\n"
             "    (reg if ok else unreg)[r.raw.concept] += 1\n"
             "    usable += ok and r.value is not None and r.unit is not None and r.measured is not None\n"
             "print(f'usable rows: {usable}/{len(index)} ({100*usable/len(index):.1f}%)')\n"
             "print('top concepts not in the built-in registry:', unreg.most_common(8))"),
    ("md", "Register your own names or item ids for anything you need: "
           "`reg = ConceptRegistry(); reg.add_alias('potassium', codes=['50971'])`."),
    ("md", "## 3. Verify claims about one real patient"),
    ("code", "subject = sorted(index.patients)[0]\n"
             "recs = sorted((r for r in index.records if r.patient == subject and r.concept_id == 'creatinine' and r.value is not None),\n"
             "              key=lambda r: r.measured)\n"
             "last = recs[-1]\n"
             "as_of = last.available.strftime('%Y-%m-%dT%H:%M:%SZ')\n"
             "claims = [\n"
             "    {'claim_id': 'copy', 'concept': 'creatinine', 'value': last.raw.value, 'unit': last.raw.unit},\n"
             "    {'claim_id': 'scaled', 'concept': 'creatinine', 'value': f'{float(last.raw.value) * 1.5:.1f}', 'unit': 'mg/dL'},\n"
             "    {'claim_id': 'umol', 'concept': 'creatinine', 'value': f'{float(last.raw.value) * 88.42:.0f}', 'unit': 'umol/L'},\n"
             "    {'claim_id': 'too-early', 'concept': 'creatinine', 'value': last.raw.value, 'unit': last.raw.unit},\n"
             "]\n"
             "rep = auditor.verify(claims[:3], index, patient_id=subject, as_of=as_of)\n"
             "early = (last.measured).strftime('%Y-%m-%dT%H:%M:%SZ')   # answer written before the result was reported\n"
             "rep2 = auditor.verify(claims[3:], index, patient_id=subject, as_of=early)\n"
             "for r in list(rep) + list(rep2):\n    print(f'{r.claim_id:10s} {r.status.value:22s} {r.reason[:90]}')"),
    ("md", "## 4. Full validation\n\nFor the complete compatibility report and an error-injection evaluation with "
           "independent reference labels, run `python validation/validate_mimic_demo.py --data-dir <demo dir>` "
           "from the repository; it writes an aggregate-only `REPORT.md`."),
])

llm = nb([
    ("md", "# Auditing an LLM's answers with MedTrace\n\nPipeline: synthetic records → LLM answer → claim extraction "
           "(any LLM, using the recipe in `recipes/claim_extraction`) → extraction validation → MedTrace. "
           "Extraction problems and verification results are kept separate. The answers and extractions used here "
           "were produced by an LLM in separate sessions and are committed, so this notebook runs offline."),
    ("code", INSTALL),
    ("code", "import json, sys, urllib.request\nfrom pathlib import Path\n\n"
             "ROOT = next((p for p in [Path.cwd(), *Path.cwd().parents] if (p / 'examples' / 'llm_audit').exists()), None)\n"
             f"RAW = '{RAW}'\n"
             "def load(rel):\n"
             "    if ROOT is not None:\n        return (ROOT / rel).read_text(encoding='utf-8')\n"
             "    return urllib.request.urlopen(f'{RAW}/{rel}').read().decode('utf-8')\n\n"
             "patients = {p['patient_id']: p for p in json.loads(load('examples/llm_audit/patients.json'))}\n"
             "answers = {a['patient_id']: a['answer'] for a in json.loads(load('examples/llm_audit/llm_answers.json'))}\n"
             "extracted = json.loads(load('examples/llm_audit/extracted_claims.json'))\n"
             "ns = {}\nexec(load('recipes/claim_extraction/extract_claims.py'), ns)\nparse_llm_output = ns['parse_llm_output']\n"
             "print(len(patients), 'patients;', 'example answer:')\nprint(answers['SP008'])"),
    ("md", "## 1. Validate the extraction (no model involved)"),
    ("code", "ext = {}\nfor item in extracted:\n"
             "    pid = item['patient_id']\n"
             "    ext[pid] = parse_llm_output(json.dumps(item['extraction']), answer=answers[pid])\n"
             "print('claims:', sum(len(e.claims) for e in ext.values()),\n"
             "      '| rejected:', sum(len(e.rejected) for e in ext.values()),\n"
             "      '| unextracted sentences:', sum(len(e.unextracted) for e in ext.values()),\n"
             "      '| malformed outputs:', sum(len(e.errors) for e in ext.values()))"),
    ("md", "## 2. Verify against the records"),
    ("code", "from collections import Counter\nfrom medtrace import Auditor\n\nauditor = Auditor()\nresults = []\n"
             "for pid, e in ext.items():\n"
             "    p = patients[pid]\n"
             "    rep = auditor.verify(e.claims, p['records'], patient_id=pid, encounter_id=p['encounter_id'], as_of=p['as_of'])\n"
             "    results += [(pid, r) for r in rep]\n"
             "print(Counter(r.status.value for _, r in results))\n"
             "for pid, r in results:\n"
             "    if r.status.value != 'SUPPORTED':\n"
             "        print(f'{pid} {r.status.value:22s} {r.claim[\"text\"][:55]!r}\\n      -> {r.reason[:120]}')"),
    ("md", "The three CONTRADICTED trend claims describe a sub-interval of the stay without a window, so they were "
           "compared over the whole admission: an extraction/representation issue, not an LLM error (see "
           "`examples/llm_audit/README.md`). This is exactly the kind of finding a manual review of non-supported "
           "results should separate from real model errors."),
    ("md", "## 3. Use your own LLM\n\nReplace `my_llm` with a call to any model you are allowed to use. **Do not send "
           "real patient data to an external service unless permitted.**"),
    ("code", "system_prompt = load('recipes/claim_extraction/prompt.md').split('```text')[1].split('```')[0]\n"
             "def my_llm(prompt: str) -> str:\n"
             "    # e.g. return client.chat(...).text  - here we return a canned extraction so the cell runs offline\n"
             "    return json.dumps({'claims': [{'claim_id': 'c1', 'kind': 'value', 'concept': 'potassium', 'value': '9.9',\n"
             "                                   'unit': 'mmol/L', 'text': 'potassium is 9.9 mmol/L'}], 'unextracted': []})\n"
             "answer = 'The potassium is 9.9 mmol/L.'\n"
             "e = ns['extract_with_llm'](answer, my_llm, system_prompt)\n"
             "p = patients['SP001']\n"
             "print(e.rejected or [r.status.value for r in auditor.verify(e.claims, p['records'], patient_id='SP001', as_of=p['as_of'])])"),
])

for name, n in (("01_quickstart.ipynb", quick), ("02_mimic_demo.ipynb", mimic), ("03_audit_llm_outputs.ipynb", llm)):
    nbf.write(n, HERE / name)
    print("wrote", name)
