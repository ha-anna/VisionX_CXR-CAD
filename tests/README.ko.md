[English](README.md) | [한국어](README.ko.md)

# 테스트

`src/` 코드에 대한 자동화된 테스트입니다. `src/`의 구조를 그대로 따릅니다. 예를 들어 `src/data/`의 테스트는 `tests/data/test_split.py`에 둡니다.

테스트에는 실제 환자 영상을 사용하지 마십시오. 작은 합성 영상이나 생성된 픽스처를 사용합니다.

`tests/models/preprocessing_golden.json`에는 전처리 출력의 지문(fingerprint)이 저장되어 있습니다. 전처리를 의도적으로 바꾼 경우 `UPDATE_GOLDEN=1 python -m pytest tests/models/test_preprocessing.py -k golden`으로 다시 생성하고, PR에 변경 내용을 설명하십시오.
`tests/models/test_predict_matches_api.py`는 같은 입력에 대해 단독 스크립트(평가 결과를 만든 `src/models/predict.py`)와 API(`src/models/inference.py`와 `/predict`)가 같은 모델 입력, 앙상블 점수, 보정된 점수, 표시된 소견, Top-1을 내는지 확인합니다. 이 테스트는 두 설정 파일을 읽습니다. 학습 실행에서 나온 `tests/models/data/final_config.json`과, 배포된 번들의 설정을 복사한 `tests/models/data/inference_config.json`입니다. 새 모델 번들을 배포하면 두 파일을 모두 새 파일로 바꾸십시오.
