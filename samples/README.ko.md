[English](README.md) | [한국어](README.ko.md)

# 샘플

`sample-xray.dcm`은 `scripts/make_sample_dicom.py`가 기본 제공 PNG 샘플로 만든 합성 DICOM 파일입니다.
실제 환자 데이터는 들어 있지 않습니다. 환자 이름, ID, 생년월일, 기관은 VisionX가 이 정보를
제거하는 것을 확인할 수 있도록 일부러 가짜 값으로 넣었습니다.

대시보드에서 이 파일을 업로드하여 DICOM 처리 과정을 확인할 수 있습니다. 다시 생성하려면 다음을 실행합니다.

```bash
make sample-dicom
```
