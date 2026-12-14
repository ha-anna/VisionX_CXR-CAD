[English](README.md) | [한국어](README.ko.md)

# Samples

`sample-xray.dcm` is a synthetic DICOM file made from the bundled PNG sample by
`scripts/make_sample_dicom.py`. It contains no real patient data. The patient name, ID,
birth date and institution are deliberately fake so you can see that VisionX removes them.

Upload it in the dashboard to try the DICOM path. To recreate it:

```bash
make sample-dicom
```