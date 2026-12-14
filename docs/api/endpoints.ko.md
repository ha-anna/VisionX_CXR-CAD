# API 레퍼런스

[English](endpoints.md) | [한국어](endpoints.ko.md)

[설정](configuration.ko.md)에 설명된 대로 `API_URL`을 설정하세요. 기계 판독 가능한 명세(contracts)는 실시간 OpenAPI 스키마를 참조하세요.

| 메서드 | 경로 | 용도 |
|---|---|---|
| GET | `/` | HTML 랜딩 페이지 (스키마에서 제외됨) |
| GET | `/health` | 모델 준비 상태 (시작 시 웜업 예측 수행) |
| POST | `/predict` | 다중 레이블 예측 |
| POST | `/gradcam` | 선택한 소견(finding)에 대한 설명 생성 |
| GET | `/uptime` | 가용성 이력 |

## 헬스 체크 (Health)

```bash
curl "${API_URL}/health"
```

예상 응답: `{"status":"ok","model_loaded":true,"mode":"ensemble","model_version":"<bundle>"}`. 시작 시 API는 빈 이미지로 1회 예측을 실행하며, 이에 실패하면 `/health`는 `model_loaded: false`와 함께 503을 반환하여 컨테이너 헬스 체크 및 배포가 실패하도록 합니다.

## 예측 (Prediction)

`SAMPLE_IMAGE`에 허용된 비식별화 PNG, JPEG 또는 DICOM 파일을 지정하세요.

```bash
curl -F "file=@${SAMPLE_IMAGE}" "${API_URL}/predict"
```

| 응답 필드 | 타입 / 의미 |
|---|---|
| `schema_version` | string, 응답 계약(contract) 버전 |
| `model_version` | string, 모델 식별자 |
| `scores` | 레이블별 점수 매핑 |
| `detected_diseases` | `{name, score}` 객체 배열 |
| `top1` | `{name, score, detected}` |
| `heatmap_base64` | 긴 변 기준 최대 1024 px의 Base64 PNG 형식 Top-1 오버레이; `include_heatmap=false`로 호출 시 null |
| `inference_time_ms` | 예측 핸들러 내부에서 측정된 시간 (추론 및 `include_heatmap=false`가 아닌 경우 Top-1 Grad-CAM 포함; 이전의 멀티파트 파싱, 응답 직렬화 및 네트워크 전송 시간은 제외) |
| `thresholds_applied` | boolean |
| `cutoffs` | `operating_point`의 운영점에 따른 레이블별 임계값(cutoff) 매핑 |
| `operating_point` | `youden_j`, `sensitivity_90`, `specificity_90` 중 하나. `cutoffs`와 `detected_diseases`에 사용된 기준값의 운영점이며, 기준값이 없으면 null |
| `operating_points` | 모델에 있는 모든 운영점의 기준값(이름별). 클라이언트가 다시 요청하지 않고 운영점을 바꿀 수 있음. 기준값이 없으면 비어 있음 |

`operating_point` 쿼리 파라미터로 기준값을 고릅니다. `youden_j`(균형, 기본값), `sensitivity_90`(고민감도, 선별용), `specificity_90`(고특이도, 의심 소견 확인용) 중 하나입니다. 모델에 없는 이름을 보내면 422를 반환합니다. 예: `curl -F "file=@${SAMPLE_IMAGE}" "${API_URL}/predict?operating_point=specificity_90"`.

소견의 점수가 해당 임계값(cutoff) 이상이면 탐지된 것으로 표시(flagged)됩니다. 가장 높은 점수를 받았다고 해서 반드시 탐지된 것으로 표시되는 것은 아닙니다. 임계값이 누락된 경우를 이상 없음(all-clear)으로 표시해서는 안 됩니다. 활성 번들이 레이블과 순서를 정의하며, 대시보드는 [대시보드 설정](../../src/dashboard/settings.py)에 있는 14개의 정확한 이름을 필요로 합니다. [schemas.py](../../src/api/schemas.py)의 `LABELS`는 표준 세트를 문서화하지만 응답 딕셔너리 키를 제한하지는 않습니다.

`/predict`는 `include_heatmap=false`로 호출하지 않는 한 Top-1 Grad-CAM 오버레이를 생성합니다. 대시보드는 해당 옵션을 사용하며 `/gradcam`을 통해 히트맵을 요청합니다. `/predict`와 달리 `/gradcam`은 활성화 맵(activation map)이 비어 있을 때 null을 반환합니다.

## Grad-CAM

```bash
curl -F "file=@${SAMPLE_IMAGE}" "${API_URL}/gradcam?disease=Infiltration"
```

쿼리 파라미터 `disease`는 활성 레이블과 일치해야 합니다. `{disease, heatmap_base64, layer_base64}`를 반환합니다. `heatmap_base64`는 긴 변 기준 최대 1024 px로 축소된 오버레이(더 작은 이미지는 원래 크기 유지)이며, `layer_base64`는 대시보드가 이미지 자체 위에 겹쳐 표시하는 최대 512 px 크기의 투명 RGBA 히트맵입니다. 설명(활성화 맵)이 비어 있는 경우 두 필드 모두 null이 됩니다. 설명은 모든 DenseNet-121 폴드(folds)에 대한 Grad-CAM을 평균하여 생성됩니다.

## DICOM 업로드

`/predict` 및 `/gradcam`은 DICOM 파일도 허용합니다(`DICM` 마커 또는 `.dcm`/`.dicom` 확장자로 감지). API는 환자 식별자 및 개인 태그를 제거하고 픽셀을 8비트 PNG로 변환한 후 일반 PNG와 동일하게 처리하며, DICOM 헤더는 유지하지 않습니다. 지원 형식: 모달리티(modality)가 CR, DX, RG, OT이거나 없는 단일 프레임, 비압축 그레이스케일 이미지. 그 외 파일(예: CT, 다중 프레임, 컬러, 압축됨, 회전됨 또는 `BurnedInAnnotation = YES`로 표시된 파일)은 사유와 함께 400을 반환합니다. 10 MB 업로드 제한도 동일하게 적용되며, 대시보드는 더 큰 DICOM 이미지를 전송하기 전에 축소합니다. 자세한 내용은 [dicom.py](../../src/api/dicom.py)를 참조하세요.

## 가동 시간 (Uptime)

`status`, `uptime`(백분율 또는 null), 그리고 `days`(`date`와 `uptime`을 포함한 기록)를 반환합니다. 조회 기간은 오늘을 포함한 30일(UTC 달력 기준)입니다. 대기 중이거나 사용할 수 없는 이력은 0이 아닌 null로 표시됩니다. 자세한 내용은 [uptime.py](../../src/api/uptime.py)를 참조하세요. 결과는 60초 동안 캐시되며, 실패 응답은 캐시되지 않습니다.

## 오류 (Errors)

| 상태 코드 | 의미 |
|---|---|
| 400 | 잘못된 이미지, 디코딩 실패 또는 지원되지 않는 DICOM (`/predict` 및 `/gradcam` 공통) |
| 413 | 요청, 파일 또는 이미지가 크기 제한을 초과함 |
| 415 | 지원되지 않는 형식 |
| 422 | 필수 파라미터 누락 또는 알 수 없는 소견 |
| 429 | 요청 속도 제한 초과 |
| 503 | 서버 혼잡(Busy), 모델 사용 불가/처리 실패 또는 모니터링 실패 |

애플리케이션 오류에는 일반적으로 `detail` 필드가 포함되며, 프록시 오류에는 본문이 없을 수 있습니다. 속도 제한 및 혼잡 응답에는 `Retry-After` 헤더가 포함됩니다. 대시보드는 예측 실패 후에도 업로드된 이미지를 유지하지만 예측 결과는 지웁니다. Grad-CAM 실패 시에는 예측 점수를 유지하고 오버레이만 지웁니다. 잘못된 교체 파일을 업로드할 경우 현재 검사(study)가 유지됩니다. 제한 사항에 대한 자세한 내용은 [보안](security.ko.md)을, 정확한 타입은 [schemas](../../src/api/schemas.py)를 참조하세요.