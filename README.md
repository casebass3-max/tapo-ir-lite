# Tapo IR Lite

Tapo H1xx IR 허브(예: H110)에 저장된 IR 리모컨을 Home Assistant에서 쓰게
해 주는 **송신 전용** 통합입니다. 저장된 IR 버튼은 버튼 엔티티 하나씩,
저장된 리모컨은 `remote` 엔티티 하나씩이 되고, 에어컨 프로필은 `climate`
엔티티로도 들어옵니다.

[Loadst0ne/tapo-ir-hub](https://github.com/Loadst0ne/tapo-ir-hub) v2.1.0
(MIT)을 줄여서 고친 포크입니다. 프로토콜 분석의 공은 원작자에게 있습니다.

## 원본과 다른 점

| 항목 | Tapo IR Hub 2.1.0 | Tapo IR Lite |
|---|---|---|
| 연결 방식 | 공유 TP-Link 세션 또는 직접 연결(계정 입력) | **공유 TP-Link 세션만** |
| 저장하는 자격 증명 | 직접 연결 시 Tapo 비밀번호 저장 | **없음** |
| 외부 Python 패키지 | `plugp100` | **없음** |
| 허브에 보낼 수 있는 명령 | 송신, 생성, 수정, 이름 변경, 학습, 삭제 | **`sendIrCmdById`, `sendIrCmdByStatus`만** (코드에서 허용 목록으로 제한) |
| 관리자 웹소켓 API·관리 카드 | 있음 | **제거** |
| 조회 방식 | core TP-Link 코디네이터를 강제로 새로 고침 | **core 코디네이터가 이미 받아 둔 데이터만 읽음** |
| `remote.send_command` 제한 | 반복·간격 제한 없음 | **반복 1~20회, 간격 0~5초, 호출당 최대 30회 송신** |
| 공유 허브가 없을 때 설정 화면 | 비밀번호 입력 화면으로 넘어감 | **설정 중단** |

리모컨 관리와 버튼 학습은 Tapo 앱에서 하세요. 새로 추가한 버튼은 다음
조회 때 Tapo IR Lite에 자동으로 나타납니다.

## 필요 조건

- Home Assistant 2026.8 이상
- H1xx 허브가 core **TP-Link Smart Home** 통합에 이미 등록돼 있고,
  허브에 IR 리모컨이 하나 이상 저장돼 있어야 합니다.

## 설치

1. Home Assistant에서 **설정 → 마켓플레이스**(이전 버전은 HACS)를 열고,
   이 저장소를 **통합 구성요소** 종류의 사용자 지정 저장소로 추가합니다.
   `https://github.com/casebass3-max/tapo-ir-lite`
2. **Tapo IR Lite**를 설치합니다. 필요하면 Home Assistant를 재시작합니다.
3. **설정 → 기기 및 서비스 → 통합 구성요소 추가 → Tapo IR Lite**에서
   목록의 허브를 고릅니다. 목록이 비어 있으면 설정이 중단되며,
   비밀번호는 묻지 않습니다.

수동 설치: `custom_components/tapo_ir_lite` 폴더를 Home Assistant의
`config/custom_components/` 폴더에 복사하고 재시작합니다.

## 엔티티

- `button.<리모컨>_<버튼>`: 저장된 버튼마다 하나. 예: TV *홈*, *음소거*,
  *볼륨 +*, *볼륨 -*
- `remote.<리모컨>`: `remote.send_command` 지원. `command`에는 버튼의
  프로토콜 이름, 표시 이름, slug를 쓸 수 있습니다.
- `climate.<리모컨>`: 에어컨 프로필(모드, 온도)
- 허브: 발견된 리모컨 수·마지막 조회 시각 센서, *Re-read remotes* 버튼
  (core 통합의 데이터를 바로 다시 읽음)

## 제한 사항

- IR은 단방향입니다. Home Assistant는 기기의 실제 상태를 알 수 없습니다.
- core TP-Link 통합의 내부 구조(`runtime_data.parent_coordinator`,
  하위 기기 `_info`)에 의존합니다. Home Assistant 업데이트로 동작하지 않을
  수 있습니다. 그래도 core TP-Link 통합 자체는 영향을 받지 않으며,
  수리(repair) 알림이 표시됩니다.
- Tapo는 로컬 API를 공개하지 않습니다. 허브 펌웨어 업데이트로 동작이
  바뀔 수 있습니다.

## 개발

```sh
python -m unittest discover -s tests -v
```

## 라이선스

MIT. [LICENSE](LICENSE)를 보세요. 원작자의 저작권 표기를 그대로 유지합니다.
