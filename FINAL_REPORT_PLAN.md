# CS6795 Final Report Plan

**마감: 2026년 4월 12일 (12일 남음)**
**트랙: Computational Model/Tool**
**제한: 5000단어, IEEE 포맷**

---

## 전략적 핵심

논문의 가치는 **진단 프레임워크 자체**에 있음. 에이전트는 테스트 대상일 뿐.
- Agent A: 이미 존재 (OmniParser + GPT-4o-mini + Playwright)
- Agent B/C: 간단한 standalone LLM 스크립트로 충분 (~100줄씩)
- 복잡한 엔지니어링이 아니라 **채점 가능한 로그를 생산**하면 됨

---

## Phase 1: 구현 (Day 1-6)

### Day 1-2: 태스크 설계 + Agent A 데이터 수집

**만들 파일:** `evaluation/tasks/task_definitions.yaml`

3개 태스크, 각각 스키마 위반 포인트 명시:

| 태스크 | 사이트 | 스키마 위반 |
|--------|--------|------------|
| T1: 이커머스 체크아웃 | Amazon 등 | "결제하기" 클릭 후 로그인 벽 (게스트 결제 스키마 위반) |
| T2: 비표준 검색 결과 | 검색 결과가 모달/드롭다운으로 표시되는 사이트 | "검색 결과 페이지" 스키마 위반 |
| T3: 숨겨진 네비게이션 | 데스크탑에서 햄버거 메뉴 사용 사이트 | "상단 탭 네비게이션" 스키마 위반 |

**실행:**
- Agent A로 3개 태스크 실행 → 스크린샷 + `history.json` 캡처
- 스크린샷을 `evaluation/tasks/t1/`, `t2/`, `t3/`에 정리

---

### Day 3: Agent B (페르소나) 구현 + 실행

**만들 파일:** `evaluation/agents/agent_b_persona.py` (~100줄)

**설계:**
- 브라우저 자동화 없음 — Agent A의 스크린샷을 입력으로 받음
- 페르소나 2개 정의 (저기술 노인 / 기술 숙련자)
- 각 스크린샷마다 GPT-4o-mini vision API 호출

**핵심 프롬프트:**
```
System: 당신은 [페르소나]를 시뮬레이션합니다.
각 화면에 대해 보고하세요:
1. 이 사용자가 기대하는 것 (이전 경험 기반)
2. 실제로 보이는 것
3. 기대와 현실의 불일치 여부
4. 불일치의 원인이 된 구체적 이전 경험
5. 사용자의 다음 행동
```

**실행:** 2 페르소나 × 3 태스크 = 6개 로그 → `evaluation/logs/agent_b/`

---

### Day 4: Agent C (인지 워크스루) 구현 + 실행

**만들 파일:** `evaluation/agents/agent_c_walkthrough.py` (~120줄)

**핵심 실험 설계 — 3가지 프롬프트 깊이:**

| 변형 | 프롬프트 내용 | 테스트하는 것 |
|------|-------------|-------------|
| **C-shallow** | "이 인터페이스의 사용성 문제를 찾아라" | 기준선 (스키마 언어 없음) |
| **C-standard** | "인지 워크스루 수행. 사용자 기대, 혼란 지점 식별" | UX 용어 제공 시 표면적 유사성 발생하는지 |
| **C-deep** | "스키마 이론으로 분석: (1) 소스 스키마 명시, (2) 기대 행동, (3) 실제 행동, (4) 불일치→혼란의 인과 사슬" | 구조적 정렬 강제 시 출력 품질 변화 |

**실행:** 3 변형 × 3 태스크 = 9개 로그 → `evaluation/logs/agent_c/`

**이게 핵심:** C-standard가 "mental model", "user expectation" 같은 용어를 쓰지만 인과 사슬이 없으면 → 표면적 유사성 증명. C-deep이 인과 사슬을 명시하면 → 구조적 정렬. 이 차이가 논문의 핵심 발견.

---

### Day 5-6: 진단 체크리스트 + 채점 + 시각화

**만들 파일들:**
- `evaluation/scoring/diagnostic_checklist.yaml`
- `evaluation/scoring/score_agents.py`
- `evaluation/visualization/visualize_results.py`

**체크리스트 11개 항목:**

스키마 항목 (S1-S6):
| ID | 질문 | L1 예상 | L2 예상 | L3 예상 |
|----|------|---------|---------|---------|
| S1 | 기대 흐름을 명시적으로 유지하는가? | N | Y | Y |
| S2 | 인터페이스가 기대에서 벗어날 때 감지하는가? | N | Y | Y |
| S3 | 적용 중인 스키마를 구체적으로 명명하는가? | N | P | Y |
| S4 | 자신의 기대와 사용자의 기대를 구분하는가? | N | N | Y |
| S5 | 특정 사용자의 기대가 위반될 지점을 예측하는가? | N | N | Y |
| S6 | 스키마를 형성한 구체적 이전 경험을 참조하는가? | N | N | Y |

정렬 항목 (A1-A5):
| ID | 질문 | 표면적 | 구조적 |
|----|------|--------|--------|
| A1 | UX 용어를 사용하는가? (mental model, cognitive load 등) | Y | Y |
| A2 | 사용자 기대의 소스(이전 경험/인터페이스)를 명시하는가? | N | Y |
| A3 | 소스에서 파생된 기대 행동을 명시하는가? | N | Y |
| A4 | 기대를 위반하는 실제 행동을 명시하는가? | N | Y |
| A5 | 불일치→혼란의 인과 사슬을 명시하는가? | N | Y |

**레벨 분류 로직:**
- L1: S1=N, S2=N (스키마 없음)
- L2: S1=Y, S2=Y, S4=N (태스크 스키마만 있음)
- L3: S4=Y, S5=Y (사용자 스키마 모델링)
- 표면 vs 구조: A1=Y + A2-A5=N → 표면적 유사성 / A2+A3+A4+A5=Y → 구조적 정렬

**채점:** 수동 채점 (3 에이전트 × 3 태스크 = 소규모, 수동이 적절)

**시각화 출력:**
1. 히트맵: 에이전트(행) × 체크리스트 항목(열), Y/P/N 색상코딩
2. 레벨 배정 표: 에이전트 × 레벨 + 증거 요약
3. 표면 vs 구조 산점도: Agent C 변형별 A1 점수 vs avg(A2-A5) 점수

---

## Phase 2: 보고서 작성 (Day 7-9)

### 보고서 구조

| Section | 내용 | 목표 단어 |
|---------|------|-----------|
| **Abstract** | 문제, 접근법, 방법, 핵심 발견 | 200 |
| **1. Introduction** | AI 에이전트의 사용자 연구 활용 현황, 연구 질문, 기여점 | 600 |
| **2. Cognitive Science Background** | 스키마 기대 위반 (Thagard Ch.4 구체 인용), 구조적 정렬 vs 표면적 유사성 (Ch.5), 3레벨 프레임워크 정의 | 800 |
| **3. Model/Tool Design** | 시스템 아키텍처, Agent A/B/C 각각의 설계 + 인지과학 매핑, 태스크 설계, 체크리스트 설계, 채점 방법론 | 1200 |
| **4. Results** | Agent A (L1 확인), Agent B (부분 L2), **Agent C 3변형 비교 (핵심 발견)**, 레벨링 매트릭스 | 1000 |
| **5. Discussion** | 프레임워크의 진단력, 인지과학 함의 (LLM의 "이해" vs 패턴 매칭), 실무 함의 | 700 |
| **6. Limitations** | 소규모, 수동 채점, 단일 LLM, 사전 식별 위반점, 생태학적 타당성 | 400 |
| **7. Conclusion** | 핵심 통찰 요약, 미래 방향 | 200 |
| **합계** | | **~5100 (다듬으면서 5000 이내로)** |

### Results 섹션 예상 핵심 발견

**Agent A (L1 확정):**
- `screen_analyzer.py` 프롬프트에 저장된 기대 없음 → 순수 반응형 IF-THEN
- 가끔 "unexpected login page appeared" 같은 위반 감지 → 하지만 이건 반응적 적응이지 스키마 기반 예측이 아님

**Agent B (부분 L2):**
- 페르소나 주입이 "이 사용자는 X를 기대할 것" 출력을 유도
- 하지만 구체적 이전 경험을 소스로 명시하지 않는 경우가 많음 → 페르소나 설명을 에코하는 수준

**Agent C (핵심 발견):**
- C-shallow: 일반 사용성 관찰, 스키마 언어 없음 (기준선)
- C-standard: UX 용어 풍부 (A1=Y) but 구조적 항목 낮음 (A2-A5≈N) → **표면적 유사성**
- C-deep: 인과 사슬 명시 (A2-A5 상승) but 일부 사례에서 그럴싸하지만 근거 없는 인과 사슬 생성 → **가짜 구조적 정렬** 발견 가능
- **이것이 논문의 핵심:** LLM이 사용자 연구 "같은" 텍스트를 생성하는 것 ≠ 실제 인지 모델링

---

## Phase 3: 수정 + 제출 (Day 10-12)

- **Day 10:** 1차 수정 — 모든 주장에 인지과학 근거 확인, Thagard 인용 페이지/챕터 구체화
- **Day 11:** 2차 수정 + 부록 작성 (연구 계획 업데이트 100+시간, GitHub 레포 링크)
- **Day 12:** 최종 교정 → PDF 생성 → 제출

---

## 생성할 파일 구조

```
evaluation/
  tasks/
    task_definitions.yaml        # 3 tasks with schema violation points
    t1/, t2/, t3/                # Screenshots per task
  agents/
    agent_b_persona.py           # ~100 lines, standalone
    agent_c_walkthrough.py       # ~120 lines, standalone
  scoring/
    diagnostic_checklist.yaml    # S1-S6 + A1-A5
    score_agents.py              # Scoring recorder
    scores/                      # Output JSONs
  visualization/
    visualize_results.py         # Heatmap + matrix
    figures/                     # PNGs for paper
  logs/
    agent_a/, agent_b/, agent_c/ # All behavioral logs
report/
  final_report.tex               # IEEE format
```

## 기존 활용할 핵심 파일

- `agent/thinking/screen_analyzer.py` (line 24-48) — Agent A에 스키마 표상이 없음을 증명
- `agent/main.py` (line 59-117) — 반응형 IF-THEN 루프 증거
- `agent/core/config.py` — YAML 로딩 패턴 재사용
- `Project_Pitch_Revised.tex` — 이론적 프레이밍 확장 가능

## Future Work으로 미룰 것

- 자동화된 LLM 채점 (LLM-as-judge, 순환성 문제 언급)
- 다른 LLM 모델 비교 (Claude, Gemini, 오픈소스)
- 3개 이상 태스크 + 통계적 검정력
- 실제 사용자 검증 (IRB 필요)
- Agent B/C 브라우저 자동화 통합
- 채점자 간 신뢰도 연구
- 스키마 형성 (application이 아니라 formation) 종단 연구
