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

