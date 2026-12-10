"""Clinical concept registry.

A *concept* identifies **what** was measured (e.g. serum potassium). MedTrace
only compares a claim with evidence records that resolve to the *same* concept
id. There is no fuzzy or similarity-based matching: two different names that
are not registered as aliases of one concept are treated as different concepts.

The built-in registry is intentionally small and conservative. It does **not**
ship LOINC (or other) codes, because codes are specimen/property specific and
a wrong code mapping would silently cause false matches. Register your own
codes with :meth:`ConceptRegistry.register` or :meth:`ConceptRegistry.add_alias`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

__all__ = ["Concept", "ConceptRegistry", "normalize_concept_text", "default_registry", "is_missing_concept"]


_MISSING_MARKERS = frozenset({"na", "n/a", "nan", "none", "null", "nat", "#n/a", "-"})


def is_missing_concept(text: object) -> bool:
    """``True`` for empty values and common missing-value markers (``NA``, ``N/A``, ...)."""
    if text is None:
        return True
    try:
        if text != text:  # NaN
            return True
    except Exception:  # pragma: no cover
        pass
    return str(text).strip().lower() in _MISSING_MARKERS or str(text).strip() == ""


def normalize_concept_text(text: object) -> str:
    """Normalise spelling only: case, whitespace, ``_``/``-`` separators."""
    s = str(text).strip().lower()
    s = re.sub(r"[_\-,]+", " ", s)  # "Calcium, Total" (MIMIC) == "calcium total"
    s = re.sub(r"\s+", " ", s)
    return s.strip(" .:")


@dataclass(frozen=True)
class Concept:
    """A measurable clinical concept.

    Attributes:
        id: canonical identifier (lowercase).
        display: human readable name.
        dimensions: physical dimensions in which values of this concept may be
            expressed (see :mod:`medtrace.units`). Empty means "any single
            dimension, no cross-dimension conversion".
        canonical_unit: unit used for reporting trends / defaults.
        aliases: alternative names (matched after normalisation).
        codes: external codes (e.g. LOINC, local item ids) - user supplied.
        molar_mass: g/mol, enables mass <-> molar conversion.
        valence: absolute charge, enables molar <-> equivalent conversion.
        unitless: values carry no unit (pH, INR, scores). A missing unit is
            then acceptable.
    """

    id: str
    display: str
    dimensions: Tuple[str, ...]
    canonical_unit: Optional[str]
    aliases: Tuple[str, ...] = ()
    codes: Tuple[str, ...] = ()
    molar_mass: Optional[float] = None
    valence: Optional[int] = None
    unitless: bool = False
    note: str = ""


_BUILTIN: Tuple[Concept, ...] = (
    Concept("sodium", "Sodium", ("molar_concentration", "equivalent_concentration", "mass_concentration"), "mmol/L",
            ("na+", "serum sodium", "plasma sodium", "sodium serum"), molar_mass=22.98977, valence=1),
    Concept("potassium", "Potassium", ("molar_concentration", "equivalent_concentration", "mass_concentration"),
            "mmol/L",
            ("k", "serum potassium", "plasma potassium", "potassium serum"), molar_mass=39.0983, valence=1),
    Concept("chloride", "Chloride", ("molar_concentration", "equivalent_concentration", "mass_concentration"),
            "mmol/L",
            ("cl", "serum chloride", "chloride serum"), molar_mass=35.453, valence=1),
    Concept("bicarbonate", "Bicarbonate", ("molar_concentration", "equivalent_concentration"), "mmol/L",
            ("hco3", "bicarb", "serum bicarbonate"), valence=1),
    Concept("anion gap", "Anion gap", ("molar_concentration", "equivalent_concentration"), "mmol/L",
            ("ag",), valence=1),
    Concept("glucose", "Glucose (blood/serum/plasma)", ("mass_concentration", "molar_concentration"), "mg/dL",
            ("blood glucose", "serum glucose", "plasma glucose", "glu"), molar_mass=180.156),
    Concept("creatinine", "Creatinine (serum/plasma)", ("mass_concentration", "molar_concentration"), "mg/dL",
            ("cr", "creat", "serum creatinine", "scr"), molar_mass=113.118),
    Concept("bun", "Blood urea nitrogen", ("mass_concentration", "molar_concentration"), "mg/dL",
            ("blood urea nitrogen", "urea nitrogen"), molar_mass=28.0134,
            note="molar values are expressed as mmol of urea (2 N atoms per urea)"),
    Concept("urea", "Urea", ("mass_concentration", "molar_concentration"), "mmol/L",
            ("serum urea",), molar_mass=60.06),
    Concept("calcium", "Calcium (total)", ("mass_concentration", "molar_concentration", "equivalent_concentration"),
            "mg/dL", ("ca", "total calcium", "serum calcium", "calcium total"), molar_mass=40.078, valence=2),
    Concept("ionized calcium", "Calcium (ionized)",
            ("mass_concentration", "molar_concentration", "equivalent_concentration"),
            "mmol/L", ("ica", "free calcium", "calcium ionized"), molar_mass=40.078, valence=2),
    Concept("magnesium", "Magnesium", ("mass_concentration", "molar_concentration", "equivalent_concentration"),
            "mg/dL", ("serum magnesium",), molar_mass=24.305, valence=2),
    Concept("phosphate", "Phosphate (as phosphorus)", ("mass_concentration", "molar_concentration"), "mg/dL",
            ("phosphorus", "phos", "inorganic phosphate"), molar_mass=30.973762),
    Concept("lactate", "Lactate", ("molar_concentration", "mass_concentration"), "mmol/L",
            ("lactic acid", "serum lactate", "blood lactate"), molar_mass=90.08),
    Concept("hemoglobin", "Hemoglobin", ("mass_concentration", "molar_concentration"), "g/dL",
            ("hgb", "hb", "haemoglobin"), molar_mass=16114.5,
            note="molar values use the monomer (Fe) basis: 1 g/dL = 0.6206 mmol/L"),
    Concept("hematocrit", "Hematocrit", ("fraction",), "%", ("hct", "haematocrit")),
    Concept("wbc", "White blood cell count", ("number_concentration",), "10^9/L",
            ("white blood cells", "white blood cell count", "leukocytes", "wbc count", "leukocyte count")),
    Concept("platelets", "Platelet count", ("number_concentration",), "10^9/L",
            ("plt", "platelet count", "platelet")),
    Concept("rbc", "Red blood cell count", ("number_concentration",), "10^12/L",
            ("red blood cells", "rbc count", "erythrocytes", "red blood cell count")),
    Concept("albumin", "Albumin (serum)", ("mass_concentration",), "g/dL", ("alb", "serum albumin")),
    Concept("total bilirubin", "Bilirubin (total)", ("mass_concentration", "molar_concentration"), "mg/dL",
            ("bilirubin", "tbili", "bilirubin total", "t bili"), molar_mass=584.66),
    Concept("alt", "Alanine aminotransferase", ("activity_concentration",), "U/L",
            ("alanine aminotransferase", "sgpt", "alat", "alanine aminotransferase (alt)")),
    Concept("ast", "Aspartate aminotransferase", ("activity_concentration",), "U/L",
            ("aspartate aminotransferase", "sgot", "asat", "aspartate aminotransferase (ast)",
             "asparate aminotransferase (ast)")),
    Concept("alkaline phosphatase", "Alkaline phosphatase", ("activity_concentration",), "U/L", ("alp",)),
    Concept("crp", "C-reactive protein", ("mass_concentration",), "mg/L",
            ("c reactive protein", "c-reactive protein")),
    Concept("procalcitonin", "Procalcitonin", ("mass_concentration",), "ng/mL", ("pct test",)),
    Concept("troponin i", "Troponin I", ("mass_concentration",), "ng/L", ("tni", "ctni", "cardiac troponin i")),
    Concept("troponin t", "Troponin T", ("mass_concentration",), "ng/L", ("tnt", "ctnt", "cardiac troponin t")),
    Concept("inr", "International normalized ratio", ("dimensionless",), "1",
            ("international normalized ratio", "pt inr", "inr(pt)", "inr (pt)"), unitless=True),
    Concept("ph", "pH (blood)", ("dimensionless",), "1", ("blood ph", "arterial ph"), unitless=True),
    Concept("pco2", "pCO2", ("pressure",), "mmHg", ("paco2", "partial pressure of carbon dioxide")),
    Concept("po2", "pO2", ("pressure",), "mmHg", ("pao2", "partial pressure of oxygen")),
    Concept("spo2", "Oxygen saturation (pulse oximetry)", ("fraction",), "%",
            ("pulse oximetry", "oxygen saturation spo2")),
    Concept("fio2", "Fraction of inspired oxygen", ("fraction",), "%", ("inspired oxygen fraction",)),
    Concept("heart rate", "Heart rate", ("frequency",), "/min", ("hr", "pulse", "pulse rate")),
    Concept("respiratory rate", "Respiratory rate", ("frequency",), "/min", ("rr", "resp rate")),
    Concept("systolic blood pressure", "Systolic blood pressure", ("pressure",), "mmHg",
            ("sbp", "systolic bp", "systolic pressure")),
    Concept("diastolic blood pressure", "Diastolic blood pressure", ("pressure",), "mmHg",
            ("dbp", "diastolic bp", "diastolic pressure")),
    Concept("mean arterial pressure", "Mean arterial pressure", ("pressure",), "mmHg", ("map",)),
    Concept("temperature", "Body temperature", ("temperature",), "degC", ("temp", "body temperature")),
    Concept("weight", "Body weight", ("mass",), "kg", ("body weight",)),
    Concept("height", "Body height", ("length",), "cm", ("body height",)),
    Concept("urine output", "Urine output (rate)", ("volume_rate",), "mL/h", ("uo",)),
    Concept("hba1c", "Hemoglobin A1c (NGSP %)", ("fraction",), "%",
            ("hemoglobin a1c", "a1c", "glycated hemoglobin", "glycohemoglobin", "% hemoglobin a1c"),
            note="IFCC mmol/mol is NOT converted (non-linear master equation)"),
    Concept("total cholesterol", "Cholesterol (total)", ("mass_concentration", "molar_concentration"), "mg/dL",
            ("cholesterol", "cholesterol total"), molar_mass=386.65),
    Concept("triglycerides", "Triglycerides", ("mass_concentration", "molar_concentration"), "mg/dL",
            ("tg", "triglyceride"), molar_mass=885.7),
    Concept("uric acid", "Uric acid", ("mass_concentration", "molar_concentration"), "mg/dL",
            ("urate",), molar_mass=168.11),
    Concept("ferritin", "Ferritin", ("mass_concentration",), "ng/mL", ()),
    Concept("tsh", "Thyroid stimulating hormone", ("activity_concentration",), "mU/L",
            ("thyroid stimulating hormone", "thyrotropin")),
    Concept("gcs", "Glasgow coma scale (total)", ("dimensionless",), "1",
            ("glasgow coma scale", "gcs total"), unitless=True),
    # ---- added in 0.2.0 from the MIMIC-IV 3.1 coverage analysis -------------------------------------------
    Concept("mcv", "Mean corpuscular volume", ("volume",), "fL", ("mean corpuscular volume",)),
    Concept("mch", "Mean corpuscular hemoglobin", ("mass",), "pg", ("mean corpuscular hemoglobin",)),
    Concept("mchc", "Mean corpuscular hemoglobin concentration", ("mass_concentration",), "g/dL",
            ("mean corpuscular hemoglobin concentration",)),
    Concept("rdw", "Red cell distribution width (CV)", ("fraction",), "%",
            ("red cell distribution width", "rdw cv")),
    Concept("rdw sd", "Red cell distribution width (SD)", ("volume",), "fL",
            ("red cell distribution width sd",)),
    Concept("pt", "Prothrombin time", ("time",), "s", ("prothrombin time",)),
    Concept("ptt", "Partial thromboplastin time", ("time",), "s",
            ("aptt", "partial thromboplastin time", "activated partial thromboplastin time")),
    Concept("egfr mdrd", "Estimated GFR (MDRD equation)", ("normalized_clearance",), "mL/min/1.73m2",
            ("estimated gfr (mdrd equation)", "estimated gfr (mdrd)", "egfr (mdrd)"),
            note="equations are separate concepts; a bare 'eGFR' is not registered"),
    Concept("egfr ckd epi 2021", "Estimated GFR (CKD-EPI 2021 refit)", ("normalized_clearance",), "mL/min/1.73m2",
            ("estimated gfr (ckd epi refit)", "egfr (ckd epi 2021)", "estimated gfr (ckd epi 2021)"),
            note="the 2009 CKD-EPI equation is a different concept and is not registered"),
    Concept("lymphocytes", "Lymphocytes (% of WBC)", ("fraction",), "%", ("lymphocytes %", "lymph %")),
    Concept("neutrophils", "Neutrophils (% of WBC)", ("fraction",), "%", ("neutrophils %", "neut %")),
    Concept("monocytes", "Monocytes (% of WBC)", ("fraction",), "%", ("monocytes %",)),
    Concept("eosinophils", "Eosinophils (% of WBC)", ("fraction",), "%", ("eosinophils %",)),
    Concept("basophils", "Basophils (% of WBC)", ("fraction",), "%", ("basophils %",)),
    Concept("absolute lymphocyte count", "Lymphocytes (absolute)", ("number_concentration",), "10^9/L",
            ("lymphocytes absolute", "absolute lymphocytes")),
    Concept("absolute neutrophil count", "Neutrophils (absolute)", ("number_concentration",), "10^9/L",
            ("neutrophils absolute", "absolute neutrophils", "anc")),
    Concept("absolute monocyte count", "Monocytes (absolute)", ("number_concentration",), "10^9/L",
            ("monocytes absolute", "absolute monocytes")),
    Concept("absolute eosinophil count", "Eosinophils (absolute)", ("number_concentration",), "10^9/L",
            ("eosinophils absolute", "absolute eosinophils")),
    Concept("absolute basophil count", "Basophils (absolute)", ("number_concentration",), "10^9/L",
            ("basophils absolute", "absolute basophils")),
    Concept("reticulocytes", "Reticulocytes (%)", ("fraction",), "%",
            ("reticulocyte count automated", "reticulocyte count", "reticulocyte %")),
    Concept("ldh", "Lactate dehydrogenase", ("activity_concentration",), "U/L",
            ("lactate dehydrogenase", "lactate dehydrogenase (ld)", "ld")),
    Concept("ck", "Creatine kinase", ("activity_concentration",), "U/L",
            ("creatine kinase", "creatine kinase (ck)", "cpk", "creatine phosphokinase")),
    Concept("ck mb", "Creatine kinase MB (mass)", ("mass_concentration",), "ng/mL",
            ("creatine kinase mb isoenzyme", "ck mb isoenzyme", "ckmb")),
    Concept("lipase", "Lipase", ("activity_concentration",), "U/L", ()),
    Concept("amylase", "Amylase", ("activity_concentration",), "U/L", ()),
    Concept("ggt", "Gamma-glutamyltransferase", ("activity_concentration",), "U/L",
            ("gamma glutamyltransferase", "gamma glutamyl transferase", "gamma gt")),
    Concept("direct bilirubin", "Bilirubin (direct)", ("mass_concentration", "molar_concentration"), "mg/dL",
            ("bilirubin direct", "conjugated bilirubin", "dbili"), molar_mass=584.66),
    Concept("total protein", "Protein (total, serum)", ("mass_concentration",), "g/dL",
            ("protein total", "serum total protein")),
    Concept("fibrinogen", "Fibrinogen", ("mass_concentration",), "mg/dL", ("fibrinogen functional",)),
    Concept("base excess", "Base excess", ("equivalent_concentration", "molar_concentration"), "mmol/L",
            (), valence=1),
    Concept("total co2", "Total CO2", ("equivalent_concentration", "molar_concentration"), "mmol/L",
            ("calculated total co2", "tco2", "total carbon dioxide"), valence=1),
    Concept("iron", "Iron (serum)", ("mass_concentration", "molar_concentration"), "ug/dL",
            ("serum iron",), molar_mass=55.845),
    Concept("transferrin", "Transferrin", ("mass_concentration",), "mg/dL", ()),
    Concept("vitamin b12", "Vitamin B12", ("mass_concentration", "molar_concentration"), "pg/mL",
            ("cobalamin", "b12"), molar_mass=1355.37),
    Concept("folate", "Folate (serum)", ("mass_concentration", "molar_concentration"), "ng/mL",
            ("folic acid", "serum folate"), molar_mass=441.4),
    Concept("hdl cholesterol", "Cholesterol (HDL)", ("mass_concentration", "molar_concentration"), "mg/dL",
            ("cholesterol hdl", "hdl", "hdl c"), molar_mass=386.65),
    Concept("ldl cholesterol", "Cholesterol (LDL)", ("mass_concentration", "molar_concentration"), "mg/dL",
            ("cholesterol ldl calculated", "cholesterol ldl measured", "cholesterol ldl", "ldl", "ldl c"),
            molar_mass=386.65),
    Concept("serum osmolality", "Osmolality (serum/plasma)", ("osmolality",), "mOsm/kg",
            ("osmolality measured", "osmolality", "plasma osmolality")),
    Concept("esr", "Erythrocyte sedimentation rate", ("sedimentation_rate",), "mm/h",
            ("sedimentation rate", "erythrocyte sedimentation rate")),
)


class ConceptRegistry:
    """Resolve concept names / codes to :class:`Concept` objects.

    Unknown names are *not* rejected: :meth:`resolve` returns an ad-hoc concept
    whose id is ``"custom:<normalised name>"``. Such concepts only match
    evidence with exactly the same normalised name and only allow conversions
    within one physical dimension.
    """

    def __init__(self, concepts: Iterable[Concept] = (), include_builtin: bool = True) -> None:
        self._by_id: Dict[str, Concept] = {}
        self._lookup: Dict[str, str] = {}
        if include_builtin:
            for c in _BUILTIN:
                self.register(c)
        for c in concepts:
            self.register(c, replace_existing=True)

    # -- mutation -----------------------------------------------------------
    def register(self, concept: Concept, replace_existing: bool = False) -> None:
        cid = normalize_concept_text(concept.id)
        if cid.startswith("custom:"):
            raise ValueError("concept ids must not start with 'custom:'")
        if cid in self._by_id and not replace_existing:
            raise ValueError(f"concept {cid!r} already registered")
        if cid in self._by_id:
            self._remove_keys(cid)
        concept = replace(concept, id=cid)
        keys = [cid] + [normalize_concept_text(a) for a in concept.aliases]
        keys += ["code:" + str(c).strip().lower() for c in concept.codes]
        for k in keys:
            owner = self._lookup.get(k)
            if owner is not None and owner != cid:
                raise ValueError(f"alias/code {k!r} already maps to concept {owner!r}")
        self._by_id[cid] = concept
        for k in keys:
            self._lookup[k] = cid

    def _remove_keys(self, cid: str) -> None:
        for k in [k for k, v in self._lookup.items() if v == cid]:
            del self._lookup[k]

    def add_alias(self, concept_id: str, *aliases: str, codes: Sequence[str] = ()) -> None:
        """Map additional names (or codes such as MIMIC itemids) to a concept."""
        cid = normalize_concept_text(concept_id)
        if cid not in self._by_id:
            raise KeyError(f"unknown concept {concept_id!r}")
        c = self._by_id[cid]
        self.register(replace(c, aliases=c.aliases + tuple(aliases), codes=c.codes + tuple(codes)),
                      replace_existing=True)

    # -- lookup -------------------------------------------------------------
    def get(self, concept_id: str) -> Optional[Concept]:
        return self._by_id.get(normalize_concept_text(concept_id))

    def lookup(self, name: object = None, code: object = None) -> Optional[Concept]:
        """Return a registered concept for ``code`` (preferred) or ``name``."""
        if not is_missing_concept(code):
            cid = self._lookup.get("code:" + str(code).strip().lower())
            if cid is not None:
                return self._by_id[cid]
        if not is_missing_concept(name):
            cid = self._lookup.get(normalize_concept_text(name))
            if cid is not None:
                return self._by_id[cid]
        return None

    def resolve(self, name: object = None, code: object = None) -> Optional[Concept]:
        """Like :meth:`lookup` but returns an ad-hoc custom concept for unknown names."""
        c = self.lookup(name, code)
        if c is not None:
            return c
        if not is_missing_concept(name) and normalize_concept_text(name) != "":
            n = normalize_concept_text(name)
            return Concept("custom:" + n, str(name).strip(), (), None)
        if not is_missing_concept(code):
            n = str(code).strip().lower()
            return Concept("custom:code:" + n, "code " + str(code).strip(), (), None)
        return None

    def conflict(self, name: object = None, code: object = None) -> Optional[Tuple[str, str]]:
        """Return ``(name_concept_id, code_concept_id)`` if name and code resolve to different
        registered concepts, else ``None``."""
        if is_missing_concept(name) or is_missing_concept(code):
            return None
        a = self.lookup(name=name)
        b = self.lookup(code=code)
        if a is not None and b is not None and a.id != b.id:
            return a.id, b.id
        return None

    def concepts(self) -> List[Concept]:
        return sorted(self._by_id.values(), key=lambda c: c.id)

    def alias_names(self) -> List[str]:
        """All registered names/aliases (no codes), longest first."""
        return sorted((k for k in self._lookup if not k.startswith("code:")), key=lambda s: (-len(s), s))

    def __contains__(self, name: object) -> bool:
        return self.lookup(name) is not None

    def __len__(self) -> int:
        return len(self._by_id)


def default_registry() -> ConceptRegistry:
    """A fresh registry containing the built-in concepts."""
    return ConceptRegistry()
