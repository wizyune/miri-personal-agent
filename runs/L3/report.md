# 실행 기록 L3

- 상태: **rejected**
- 이벤트: E4 · posting_arrived · 메일 · 2026-12-14T10:10:00+09:00
- 공고: p-1211 2026 사회적경제 온라인 판로 지원사업 (한국사회적기업진흥원 (예시))
- 마감: 2026-12-15T18:00:00+09:00 · rev 1
- 모델: `responses:gpt-6.1-sol` — 실 LLM 호출 10회 (OpenAI Responses API, stream=true)

## 1. 입력

> [안내] 2026 사회적경제 온라인 판로 지원사업 접수

보낸 곳: 사회적기업진흥원 <support@example.org>

## 2. 원본 재확인

- 읽은 리비전: rev 1 (sha256 3898b71cbcdec3de)
- 이전 리비전: 없음(첫 공고)
- 마감: - → 2026-12-15T18:00:00+09:00

## 3. 판단

- 결과: `act` / `urgent_deadline`
- 이유: 마감까지 32시간 — 바로 말한다

근거(원문):

> 접수: 2026-12-13 ~ 2026-12-15 18:00
> 예비창업자 또는 사회적경제기업
> 온라인 스토어 운영이 가능한 자

## 4. Deep Agents가 세운 계획

- [x] 공고 원문과 마감·자격 조항 확인
- [x] 기존 처리 이력과 김하늘 프로필 확인
- [x] 자격 대조 및 지원 가치 판단
- [x] 브리핑 카드·신청서 초안 작성
- [x] 담당자 문의는 사용자 요청으로 보류

(write_todos 5회 호출 — 마지막 목록 기준)

## 5. 도구 호출

| # | 도구 | 결과 |
|---|---|---|
| 1 | `read_posting` | rev 1, sha256 3898b71cbcdec3de, 177자 |
| 2 | `check_archive` | 기록 0건 |
| 3 | `read_profile` | 프로필 로드 |
| 4 | `check_eligibility` | 자격 충족 (2개 조항) |
| 5 | `write_draft` | L3/outbox/draft_p-1211.md (590자) |
| 6 | `write_briefing_card` | L3/outbox/briefing_p-1211.html (근거 5건 검증) |

## 6. 근거 인용 검증

- rev 1 · 통과 · 인용 5건
  - 접수: 2026-12-13 ~ 2026-12-15 18:00
  - 예비창업자 또는 사회적경제기업.
  - 온라인 스토어 운영이 가능한 자.
  - 온라인 스토어 입점 및 상세페이지 제작 지원
  - 제출 서류 형식은 담당자 메일 문의로 안내한다.

## 7. 승인 요청

- 도구 `send_message` 인자 {"body": "안녕하세요. 2026 사회적경제 온라인 판로 지원사업(p-1211)에 관심이 있어 제출 서류를 준비 중입니다. 공고문에 안내된 제출 서류 형식과 필수 제출 서류 목록, 제출 방법을 알려주시겠습니까? 감사합니다.\n\n신청 예정: 팀 극림 / 김하늘", "subject": "[문의] 2026 사회적경제 온라인 판로 지원사업 제출 서류 형식", "to": "support@example.org"}
- 사용자 결정: **reject**

## 8. 결과

- `runs/L3/outbox/approval_request.json`
- `runs/L3/outbox/briefing_p-1211.html`
- `runs/L3/outbox/briefing_p-1211.json`
- `runs/L3/outbox/draft_p-1211.md`

에이전트 마지막 발화:

> 지원 검토 가치가 있어 브리핑 카드와 신청서 초안을 준비했습니다.
> 
> - **공고:** 2026 사회적경제 온라인 판로 지원사업
> - **마감:** 2026년 12월 15일 18:00
> - **자격:** 프로필상 예비창업자·온라인 스토어 운영 가능자로 충족
> - **지원 내용:** 온라인 스토어 입점 및 상세페이지 제작
> - **주의:** 제출 서류 형식과 필수 서류는 담당자 문의가 필요합니다.
> - **준비 파일**
>   - 브리핑 카드: `L3/outbox/briefing_p-1211.html`
>   - 신청서 초안: `L3/outbox/draft_p-1211.md`
> 
> 담당자 문의는 승인 요청을 보냈으나, 사용자가 직접 문의하겠다고 하여 **전송하지 않고 보류했습니다**. 신청서 초안에는 상품·스토어 정보, 사업자 증빙 등 제출 전 확정 항목을 표시해 두었습니다.

## 9. LLM 호출 기록

- 모델: `responses:gpt-6.1-sol` · OpenAI Responses API · stream=true
- 호출 10회 · 토큰 입력 53,792 / 출력 2,776

| # | 응답 ID | 지연(ms) | 입력 토큰 | 출력 토큰 | 도구 호출 |
|---|---|---|---|---|---|
| 1 | resp_9cdaf6a6857d2e865b06d23dcccb72139e20883d0b00b365 | 29528 | 3,916 | 173 | `write_todos` |
| 2 | resp_a30059aaef3c277d4577fc87fd4a80fdba6dbd50e5531edf | 22803 | 4,138 | 69 | `read_posting`, `check_archive`, `read_profile` |
| 3 | resp_7812721ebe9cdb0d83c7c20b2b35652a6caef78849828839 | 9799 | 4,788 | 156 | `write_todos` |
| 4 | resp_cbe5da7dfd5b178c4d687ef97f86603ca8f695e71f49be63 | 21734 | 5,010 | 329 | `check_eligibility` |
| 5 | resp_23a9753dc34853f7d3aa9d07731563b59af864adc51f024b | 24374 | 5,092 | 433 | `write_todos` |
| 6 | resp_764705f6c88ab9a05443bcef0fcec6f7092001ddc13f66d3 | 28174 | 5,330 | 649 | `write_briefing_card`, `write_draft` |
| 7 | resp_305ea68fad15a7378b6197afcbb89f37b9fd63cc0cd09790 | 18891 | 6,064 | 212 | `write_todos` |
| 8 | resp_1bf28a892bd8f25196edca272bcacaa7a49ca3958e5adc28 | 22050 | 6,302 | 200 | `send_message` |
| 9 | resp_75c1bd54d23f639ba71b27646fb8ace8bd3181d17ad126b5 | 32044 | 6,460 | 327 | `write_todos` |
| 10 | resp_d179f59f6ad4eb0d0ed83ea663d15e6aa3b908d24f54f15e | 15836 | 6,692 | 228 | — |
