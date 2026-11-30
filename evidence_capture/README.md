# FSL Evidence Capture

Camera-only Python desktop tool for actual landmark and prediction screenshots.
The main app and its models are unchanged. No model training is performed.

From this folder, run `powershell -ExecutionPolicy Bypass -File .\Launch-Capture.ps1`.
Use `-Camera 1` for a second camera. The main app's `.venv-browser` and
`.venv-letters` environments must already exist. No extra packages are required.

The camera opens automatically. Close the main app or another camera program
if the camera is busy, then select Start camera. A startup model error requires
closing and restarting this tool after correcting the reported file or environment.

## Capture a letter

Select Fingerspelling and hold one hand in view. All 21 joints are drawn;
wrist 0 and knuckle 9 are highlighted because they define normalization.
Show node IDs toggles numeric labels. Freeze holds the frame and result together;
Resume returns to live detection. Save capture also freezes the displayed frame.

The predicted class comes from `SVC.predict`; its displayed probability is the
`predict_proba` entry for that class. These can differ from choosing the largest
probability directly. This tool shows instantaneous image inference, without the
main app's temporal letter averaging or automatic text insertion.

## Capture a sign

Select Conversational. Both hands and valid shoulder nodes 11 and 12 are drawn,
with a shoulder midpoint cross. Face and other pose points are omitted.
Select Record sign: two seconds to prepare, then four seconds of recording.
The recording uses a fresh detector, actual sampled timestamps, and the existing
133-value frame / 2,128-value clip construction and movement check.
The final frame freezes with the **whole-clip prediction**, not a prediction of
that single frame. Select Resume or Record sign for another attempt.

The decision-score gap is an unbounded SVM score difference, not a percentage.
A gap below 0.5 requests closer review, matching the app's advisory threshold.
Missing hands, insufficient usable frames, or insufficient motion produce a
message without a fabricated prediction.

## Scores and output

Recorded dataset results are shown separately: 98.11% (1,712/1,745 usable letter
images) and 97.59% (81/83 sign test clips). These results are displayed only when
the deployed model hash matches the corresponding model in FSL MODELS. They
are not current webcam accuracy. The source model and hash are in metadata.

Each save creates `captures/<timestamp>/` with:

- `capture.png`: annotated camera frame with prediction, score, dataset test accuracy, and status inside the frame.
- `original_frame.png`: original, unmirrored camera frame.
- `landmarks.png`: annotated preview, with the selected mirror and ID settings.
- `metadata.json`: prediction, score type, landmark coordinates, UTC timestamps,
  model identity, benchmark provenance, and display settings.
- `clip_frames/`: original sampled frames for a completed sign recording, with
  actual elapsed timestamps and landmarks recorded in metadata.

Mirror preview changes only the display and overlay positions. Features always
use the original camera frame. For the paper, use these captures to illustrate
landmarks and classifier output. Use the main app to document its shared text
interface. Keep actual errors and numerical results in screenshots; successful
examples alone do not establish new webcam accuracy.

Tab navigates native controls; Space activates a focused button or checkbox.
Escape closes the tool and releases its camera, detectors, and letter worker.
