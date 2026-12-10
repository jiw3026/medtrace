# MedTrace

[English](https://github.com/jiw3026/medtrace/blob/main/README.md) | **한국어**

**AI가 맞는 숫자를 말했어도, 맞는 환자의 맞는 시점 기록을 근거로 했을까요?**

MedTrace는 AI가 환자에 대해 말한 내용을 그 환자의 구조화된 기록과 대조하는 오픈소스 Python 라이브러리입니다.
다른 LLM, API 키, GPU 없이 규칙 기반으로 결정적으로(deterministic) 동작합니다.

*의료 AI 출력을 평가하기 위한 연구·개발용 도구입니다. 임상적으로 검증된 의사결정 지원 시스템이나 범용 환각
탐지기가 아닙니다.*

**[브라우저에서 바로 체험](https://huggingface.co/spaces/jiw3026/MedTrace)** (설치 불필요, 합성 데이터, 화면 언어 EN/한국어 전환) ·
`pip install medtrace` ·
[Colab 빠른 시작](https://colab.research.google.com/github/jiw3026/medtrace/blob/main/notebooks/01_quickstart.ipynb) ·
[벤치마크](https://huggingface.co/datasets/jiw3026/MedTrace-Bench) ·
[문제 보고](https://github.com/jiw3026/medtrace/issues/new/choose)

![MedTrace Playground 실행 화면](https://raw.githubusercontent.com/jiw3026/medtrace/main/docs/assets/playground-demo.gif)

## 무엇을 찾아내나요?

LLM, RAG 파이프라인, 에이전트가 임상 데이터를 읽을 때 생기는 다음과 같은 오류를 찾습니다.

* 틀린 수치, 틀렸거나 환산하지 않은 단위
* 다른 환자나 다른 입원 기록의 값
* 답변 시점에는 아직 보고되지 않았던 결과를 사용한 경우(미래 정보, look-ahead)
* 최신 값이 아닌 지난 값, 틀린 추세 방향
* 서로 상충하는 기록

모든 판정에는 적용한 규칙과 판정을 결정한 기록(출처, 측정 시각, 보고 시각)이 함께 나옵니다.

| 판정 | 의미 |
|---|---|
| `SUPPORTED` | 사용할 수 있는 근거가 주장과 일치 |
| `CONTRADICTED` | 근거가 주장과 다름, 또는 환자 동일성·시점 규칙 위반 |
| `INSUFFICIENT_EVIDENCE` | 사용할 수 있는 근거가 없음. **거짓으로 판정하지 않음** |
| `CONFLICTING_EVIDENCE` | 같은 시점의 기록들이 서로 다름 |
| `NOT_VERIFIABLE` | 해석할 수 없는 문장. **절대 "검증됨"으로 처리하지 않음** |

판정 이름, Python API, CLI 옵션은 언어와 관계없이 영어로 동일합니다.

## 설치

```bash
pip install medtrace
```

Python 3.10–3.14, Windows·macOS·Linux를 지원합니다. 실행에 필요한 외부 의존성이 없고 네트워크를 사용하지 않습니다.

## 빠른 시작

### Python

```python
from medtrace import Auditor

records = [
    {"record_id": "r1", "patient_id": "P001", "concept": "potassium", "value": "5.8", "unit": "mmol/L",
     "measured_at": "2026-01-01T08:00:00Z", "available_at": "2026-01-01T08:40:00Z"},
    {"record_id": "r2", "patient_id": "P001", "concept": "glucose", "value": "99", "unit": "mg/dL",
     "measured_at": "2026-01-01T07:00:00Z", "available_at": "2026-01-01T07:30:00Z"},
]
claims = [
    {"claim_id": "c1", "kind": "text", "text": "Potassium is 5.8 mmol/L"},
    {"claim_id": "c2", "kind": "text", "text": "Glucose is 99 mmol/L"},
]

report = Auditor(availability_policy="strict").verify(claims, records, patient_id="P001",
                                                      as_of="2026-01-01T12:00:00Z")
report.summary()                 # c1 SUPPORTED, c2 CONTRADICTED (99 mg/dL = 5.5 mmol/L)
report.to_html("audit.html")     # 근거 기록을 함께 보여 주는 보고서
```

### 명령줄(CLI)

```bash
medtrace example --out demo --run      # 합성 예제 데이터를 만들고 검증한 뒤 demo/report.html 생성
medtrace verify claims.json evidence.csv --patient-id P001 \
    --as-of 2026-01-01T12:00:00Z --json report.json --html report.html --fail-on CONTRADICTED
```

`--fail-on`을 쓰면 해당 판정이 나왔을 때 종료 코드 1을 반환하므로 CI나 평가 파이프라인의 관문으로 쓸 수 있습니다.

## 한국어 지원 범위

* **지원:** 이 문서, Playground 화면 안내(EN/한국어 전환)
* **미지원:** 한국어 임상 문장 해석. 자유 문장 파서는 제한된 영어 문장만 이해합니다. 한국어 문장은
  `NOT_VERIFIABLE`로 처리되며 검증된 것으로 간주되지 않습니다. 한국어 텍스트를 다루려면 LLM 등으로 구조화된
  claim(JSON)을 먼저 만든 뒤 MedTrace에 넣으세요([claim 추출 레시피](https://github.com/jiw3026/medtrace/blob/main/recipes/claim_extraction/prompt.md)).
* 기술 문서([docs/](https://github.com/jiw3026/medtrace/tree/main/docs))는 영어로만 유지합니다.

## 내 데이터에 적용하기

* 입력 형식(JSON, JSON Lines, CSV, TSV)과 필드: [docs/schema.md](https://github.com/jiw3026/medtrace/blob/main/docs/schema.md)
* MIMIC-IV `labevents` 등 기존 데이터의 열 이름 매핑: [docs/mapping.md](https://github.com/jiw3026/medtrace/blob/main/docs/mapping.md)
* 판정 규칙 전체: [docs/rules.md](https://github.com/jiw3026/medtrace/blob/main/docs/rules.md)
* Promptfoo·DeepEval 연동 예제: [integrations/](https://github.com/jiw3026/medtrace/blob/main/integrations/README.md)

실제 환자 데이터는 본인의 컴퓨터에서만 처리하세요. MedTrace는 데이터를 외부로 보내지 않습니다.

## 검증 현황

| 항목 | 결과 |
|---|---|
| 테스트 (Python 3.10–3.14) | 모두 통과 |
| Mutation check (의도적으로 넣은 안전 버그 30개) | 30/30 탐지 |
| MedTrace-Bench (합성 1,000건) | 기대 판정과 100% 일치, 잘못된 SUPPORTED 0건. **미리 정한 합성 시나리오와 문서화된 규칙의 일치율이며 임상 정확도가 아닙니다** |
| MIMIC-IV 3.1 실제 데이터 검증 (무작위 환자 1,000명) | 오류 주입 1,000건 100% 일치, 잘못된 SUPPORTED 0건. 단, 실제 검사 기록 중 0.1.0이 아는 항목은 47%뿐(MCV·MCH·RDW, PT·PTT, ALT·AST, eGFR 등 미지원), 60만 행 기준 판정 1건당 약 0.2초. [결과](https://github.com/jiw3026/medtrace/blob/main/validation/results/mimic-iv-3.1-sample1000.md) |
| Playground 브라우저 테스트 | Chromium 통과, **Firefox·WebKit 미실행** (CI 설정 완료) |
| Promptfoo CLI 실행 | **미실행** (CI 설정 완료). DeepEval 예제는 실행 완료 |
| 임상 전문가 검토 | **받지 않음** |

자세한 내용: [검증 보고서](https://github.com/jiw3026/medtrace/blob/main/docs/validation-report.md) ·
[알려진 한계](https://github.com/jiw3026/medtrace/blob/main/docs/limitations.md)

## 피드백과 기여

버그(특히 "SUPPORTED가 나오면 안 되는데 나온" 경우), 기능 요청, 기여를 환영합니다.
[Issue 작성](https://github.com/jiw3026/medtrace/issues/new/choose) 시 실제 환자 데이터는 절대 붙이지 마세요.
Playground의 "Python 코드 복사" 버튼을 쓰면 합성 데이터로 재현 코드를 바로 만들 수 있습니다.

라이선스: Apache-2.0 · 벤치마크 데이터: CC BY 4.0
