# Local FSL browser app

The combined app opens Welcome, then Instructions, then the signing workspace
on every fresh page load. Choose **Read instructions**, then **Open workspace**.
The camera stays off until you select **Start camera**. **Help & instructions**
reopens the guide and pauses detection or cancels recording. Close Help, then
restart detection or record again when ready.

Use even lighting with your hands and upper body clearly visible. Studio
lighting is unnecessary; avoid deep shadows, glare, and strong backlighting.
Fingerspelling tracks one hand. Signs uses hand and shoulder information;
landmark detection alone does not guarantee a correct prediction, and tracking
points are not drawn on the preview. Wait for the two-second preparation
countdown, then perform one complete sign at a controlled, comfortable pace
within the four-second recording. Do not rush or repeat it within the window.

Workspace keyboard shortcuts (enabled by the **Keyboard shortcuts** switch):

| Key | Action outside editable fields and focused controls |
| --- | --- |
| Space | Add a word break after accepted letters/signs |
| Enter | Add the currently reviewed sign once |
| Backspace | Delete the last character |
| Escape | Cancel preparation or recording; close Help when open |

Letters still add automatically. Shortcuts ignore held-key repeats and leave
normal typing and focused buttons alone. Use Tab and Shift+Tab to navigate
controls, and Enter or Space to activate buttons. All actions have visible
controls, including when shortcuts are switched off. The draft is preserved
in this browser across reloads.

From this folder in Windows PowerShell, run:

```powershell
powershell -ExecutionPolicy Bypass -File .\Launch-FSL.ps1
```

The launcher uses 64-bit Python 3.12, installs the dependencies into two local
environments on first launch, and opens http://127.0.0.1:5000. Internet access
is needed for the first installation. If the older CNN app is running, stop it
first to free port 5000. Press Ctrl+C in the launcher terminal to stop this app.

The app uses the 20-sign conversational bundle in `models/conversational/`
when available. Keep the original 105-sign bundle in `export/`. To use it
explicitly, set `$env:FSL_SIGNS_VOCAB = "full"` before launching.
Keep the alphabet demo's `fsl_landmark_svm.joblib`, `hand_landmarker.task`,
and `labels.json` in `models/fingerspelling/`. The alphabet and Signs models use different
scikit-learn versions, so their classifiers load in separate processes.

In **Fingerspelling**, press **Start detection** and hold each letter steady
until it appears in the text. Lower your hand briefly to enter the same
letter twice. Press **Stop detection** to pause.

In **Signs**, press **Record sign**, wait for the countdown, and perform
one sign within four seconds. Review the prediction and choose **Add sign**
or **Record again**. The conversational mode skips recordings with little
hand movement. The SVM margin shows the prediction's decision score minus
the highest score for another sign, in score units.

Switching modes stops the current detection or recording.
Both modes use the same editable text field. The draft stays in this browser
and video frames are kept in memory. To use another camera, set
`$env:FSL_CAMERA_INDEX = "1"` before launching.

Signs mode recognizes individual signs and phrases from FSL-105. The
conversational SVM scored 81/83 (97.59%) on the official 20-sign test subset.
The original SVM scored 373/426 (87.56%) across all 105 signs. Webcam
performance depends on the signer and camera setup. The original CNN app below is a
separate entry point.

---

# FSL-PROTO — Filipino Sign Language Alphabet Classifier

A minimal Flask app for testing a trained Keras CNN that classifies Filipino
Sign Language alphabet hand gestures into 26 classes (A–Z). Test either a
photo upload or a live webcam feed. Predictions appear as a large letter and
confidence percentage in the page.

## Project files

```text
FSL-PROTO/
├── app.py
├── requirements.txt
├── fsl_cnn_model.keras
├── label_map.json
├── README.md
└── .gitignore
```

Keep `fsl_cnn_model.keras` in the same folder as `app.py`. The model is required
and loads once when the server starts. If it is distributed separately from the
repository, get it from the project owner before starting the app.

`label_map.json` is a reference. The app maps indices alphabetically itself:
`0 = A`, `1 = B`, …, `25 = Z`.

## Setup for teammates

Install Python with pip. Clone this repository or download and extract its ZIP,
then open a terminal in the folder containing `app.py`. Each teammate installs
the dependencies and runs their own local server. A webcam is required only for
live mode; image uploads work without one.

### Windows (PowerShell)

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Skip the first command if `.venv` already exists. If the `py` launcher is not
available, use `python -m venv .venv` instead. No environment activation is needed
when using the virtual environment's Python executable directly.

### macOS or Linux

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

Dependencies are `flask`, `tensorflow`, `opencv-python`, and `numpy`.

The terminal should print a startup message confirming that the model loaded
successfully and has 26 output classes. Open
[http://127.0.0.1:5000/](http://127.0.0.1:5000/) in a browser.

This address opens the server on your own computer, using your own webcam.
It does not connect to another teammate's server. Press **Ctrl+C** in the terminal
to stop the server. After changing `app.py`, stop and restart it, then refresh the
browser; automatic reload is disabled to avoid loading the model twice.

## Upload a photo

1. Under **Upload an image**, choose a gesture photo. PNG or JPEG is suitable.
2. Check the preview, then click **Predict uploaded image**.
3. Read the large predicted letter and confidence in the upload result panel.

The **entire uploaded image** is resized and classified. Webcam box size and
frame-rate settings do not apply to uploads. Keep the whole hand visible and
frame it clearly in the photo. Uploaded files are processed in memory and are
not saved by the app. Missing files and unreadable images return clear errors.
The upload result is independent of the live webcam result.

## Use the live webcam

The webcam stream starts when the page opens. Position your whole hand inside
the green square. Only the pixels inside that square are classified; everything
outside it is excluded from model input. There is no automatic hand detection.

Read the prediction in the large HTML panel below the video. Results stay
readable independently of video compression. Use one streaming browser tab at a
time. Closing the page releases the webcam.

Adjust the sliders and click **Apply settings** to update the active stream:

| Setting | Default | Range |
| --- | --- | --- |
| Centered square size | 240 × 240 pixels | 160–400 pixels, in steps of 20 |
| Prediction updates | 4 per second | 1–10 per second |
| Video frame rate | 24 fps | 10–30 fps |

The displayed feed is 640 × 480 pixels. Rates are targets, limited by camera and
computer speed. Settings reset when the server restarts. Changing the box clears
the old prediction while the app waits for a result from the new crop.

Predictions run in one background worker so inference does not block video
streaming. The app does not queue a backlog of webcam predictions. Uploads and
webcam inference share the same model and run one inference call at a time, so
an upload can briefly delay the next webcam prediction. JPEG quality is 75 to
reduce stream bandwidth.

## Model input and accuracy

The model expects a `(1, 128, 128, 3)` batch. The app resizes the image or webcam
crop to 128 × 128, converts OpenCV's BGR channels to RGB, and supplies `float32`
pixel values in the **raw 0–255 range**.

**Do not divide the input by 255.** The saved model already contains a
`Rescaling(1/255)` layer. Normalizing again would produce incorrect inputs.
The model returns 26 softmax scores; the highest score selects the letter.
Confidence is that score multiplied by 100, not measured classification accuracy.

Box size can affect accuracy because it changes the hand's scale and the amount
of background after resizing. Avoid cutting off fingers, and match the training
images' framing, lighting, and background when possible. Lower video or
prediction rates mainly delay updates and can miss rapid gesture changes.
JPEG quality affects the displayed video only; prediction uses the uncompressed
camera frame. The model always classifies a crop, even when no hand is present.

## Troubleshooting

| Problem | What to check |
| --- | --- |
| Model file missing | Place `fsl_cnn_model.keras` beside `app.py`. |
| Missing Python package | Install `requirements.txt` using the same virtual environment Python that starts the app. |
| Webcam unavailable | Connect a webcam, allow camera access for Python/desktop apps in OS privacy settings, close other camera apps or streaming tabs, then refresh. |
| Webcam stops during streaming | Check the connection and refresh. The page clears the old prediction and shows an error. |
| Upload rejected | Choose a valid readable image, preferably PNG or JPEG. |
| Port 5000 already in use | Stop the earlier Flask server with Ctrl+C before restarting. |
| Video or prediction updates are slow | Lower the prediction update rate or video frame rate, then click **Apply settings**. |
| Prediction fails | Read the error details in the server terminal. |

Uploads remain available if the webcam cannot open.

## Sharing on GitHub

Include the project files listed above. If you omit the trained model, provide
teammates with a download location and instructions to place it beside `app.py`.

`.gitignore` excludes only `.venv/`, `__pycache__/`, `*.pyc`, and `*.pyo`. These are
local environment or generated files; each teammate recreates the environment
from `requirements.txt`. The app, requirements, README, model, and label map are
not excluded. Ignoring files does not delete them or remove files already tracked
by Git.
