from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from string import ascii_uppercase
from threading import Lock
from time import monotonic, sleep

import cv2
import numpy as np
import tensorflow as tf
from flask import Flask, Response, jsonify, render_template_string, request


app = Flask(__name__)
MODEL_PATH = Path(__file__).resolve().parent / "fsl_cnn_model.keras"
LETTERS = list(ascii_uppercase)
FRAME_WIDTH, FRAME_HEIGHT = 640, 480
settings = {"box_size": 240, "prediction_fps": 4, "video_fps": 24}
settings_lock = Lock()
camera_lock = Lock()
model_lock = Lock()
prediction_state = {
    "letter": None, "confidence": None, "status": "idle",
    "message": "Start the webcam to see a prediction.",
}

# Load once at process startup. The saved model handles Rescaling(1/255).
model = tf.keras.models.load_model(MODEL_PATH)
class_count = int(model.output_shape[-1])
if class_count != len(LETTERS):
    raise ValueError(f"Expected 26 output classes, but the model has {class_count}.")
print(f"Model loaded successfully: {MODEL_PATH.name} ({class_count} output classes).", flush=True)


HTML = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>FSL Alphabet Classifier</title>
  <style>
    * { box-sizing: border-box; }
    body { margin: 0; padding: 32px 16px; font-family: system-ui, sans-serif;
           background: #f1f5f9; color: #172033; }
    main { max-width: 720px; margin: auto; padding: 24px; background: white;
           border-radius: 16px; box-shadow: 0 8px 30px #17203312; }
    h1 { margin-top: 0; font-size: 26px; }
    p { line-height: 1.5; }
    img { display: block; width: 100%; height: auto; border-radius: 8px;
          background: #172033; }
    #camera-error { padding: 16px; background: #fef2f2; color: #b91c1c;
                    border-radius: 8px; }
    [hidden] { display: none !important; }
    a { color: #2563eb; }
    form { display: grid; gap: 12px; margin: 20px 0; }
    label { display: grid; gap: 6px; }
    input { width: 100%; }
    button { padding: 10px 18px; border: 0; border-radius: 8px;
             background: #2563eb; color: white; font: inherit; cursor: pointer; }
    #settings-status { margin: 0; min-height: 24px; font-size: 14px; }
    .prediction-card { margin-top: 16px; padding: 24px; text-align: center;
                       border: 2px solid #dbeafe; border-radius: 12px;
                       background: #eff6ff; }
    .prediction-card span { font-size: 16px; color: #334155; }
    #prediction-letter, #upload-letter { display: block; font-size: clamp(64px, 15vw, 112px);
                         font-weight: 800; line-height: 1.15; color: #1e40af; }
    #prediction-confidence, #upload-confidence { margin: 8px 0; font-size: 22px; font-weight: 600; }
    #prediction-status, #upload-status { margin: 0; color: #475569; }
    #upload-preview { max-height: 320px; object-fit: contain; background: #e2e8f0; }
    #upload-status.error { color: #b91c1c; }
    button:disabled { opacity: .6; cursor: wait; }
    .upload-section { padding-bottom: 24px; margin-bottom: 24px; border-bottom: 1px solid #e2e8f0; }
  </style>
</head>
<body>
  <main>
    <h1>FSL Alphabet Classifier</h1>
    <section class="upload-section" aria-labelledby="upload-heading">
      <h2 id="upload-heading">Upload an image</h2>
      <p>Choose a photo with your whole hand clearly visible. The entire uploaded
         image is classified; the webcam square does not apply to uploads.</p>
      <form id="upload-form" action="/predict" method="post" enctype="multipart/form-data">
        <label for="upload-image">Gesture photo</label>
        <input id="upload-image" name="image" type="file" accept="image/*" required>
        <button type="submit">Predict uploaded image</button>
      </form>
      <img id="upload-preview" alt="Selected gesture photo" hidden>
      <div id="upload-result" class="prediction-card" aria-label="Uploaded image prediction" hidden>
        <span>Uploaded image prediction</span>
        <strong id="upload-letter">—</strong>
        <p id="upload-confidence">Confidence: —</p>
        <p id="upload-status" role="status" aria-live="polite"></p>
      </div>
    </section>
    <h2>Live webcam</h2>
    <p>Position your hand inside the green square. Only the area inside it is
       classified. Adjust the square and update rates below.</p>
    <form id="settings-form">
      <label>Box size: <output id="box-value">{{ box_size }} px</output>
        <input type="range" name="box_size" id="box-size" min="160" max="400"
               step="20" value="{{ box_size }}">
      </label>
      <label>Prediction updates: <output id="prediction-value">{{ prediction_fps }} / second</output>
        <input type="range" name="prediction_fps" id="prediction-fps" min="1" max="10"
               value="{{ prediction_fps }}">
      </label>
      <label>Video frame rate: <output id="video-value">{{ video_fps }} fps</output>
        <input type="range" name="video_fps" id="video-fps" min="10" max="30"
               value="{{ video_fps }}">
      </label>
      <button type="submit">Apply settings</button>
      <p id="settings-status" role="status" aria-live="polite"></p>
    </form>
    <p>Lower update rates reduce processing load. Keep your whole hand inside the square.</p>
    <img id="video-feed" src="/video_feed" width="640" height="480"
         alt="Live webcam with a fixed hand positioning square">
    <section class="prediction-card" aria-label="Current gesture prediction">
      <span>Predicted letter</span>
      <strong id="prediction-letter">—</strong>
      <p id="prediction-confidence">Confidence: —</p>
      <p id="prediction-status" role="status" aria-live="polite">Waiting for the webcam...</p>
    </section>
    <p id="camera-error" role="alert" hidden>
      The webcam stream could not start. Connect a webcam, allow camera access
      for desktop apps, and close other apps or tabs using the camera.
      <a href="/video_feed">View the error details</a>, then refresh this page to retry.
    </p>
    <p>The camera belongs to the computer running this Flask server.</p>
  </main>
  <script>
    const uploadForm = document.getElementById('upload-form');
    const uploadInput = document.getElementById('upload-image');
    const uploadPreview = document.getElementById('upload-preview');
    const uploadResult = document.getElementById('upload-result');
    const uploadLetter = document.getElementById('upload-letter');
    const uploadConfidence = document.getElementById('upload-confidence');
    const uploadStatus = document.getElementById('upload-status');
    let previewUrl;
    function showUploadPrediction(data, isError = false) {
      uploadResult.hidden = false;
      uploadLetter.textContent = data.letter || '—';
      uploadConfidence.textContent = data.confidence == null
        ? 'Confidence: —' : `Confidence: ${data.confidence.toFixed(2)}%`;
      uploadStatus.textContent = data.message;
      uploadStatus.className = isError ? 'error' : '';
    }
    uploadInput.addEventListener('change', () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
      uploadResult.hidden = true;
      const file = uploadInput.files[0];
      uploadPreview.hidden = !file;
      if (file) {
        previewUrl = URL.createObjectURL(file);
        uploadPreview.src = previewUrl;
      } else {
        uploadPreview.removeAttribute('src');
      }
    });
    uploadPreview.addEventListener('error', () => { uploadPreview.hidden = true; });
    uploadForm.addEventListener('submit', async (event) => {
      event.preventDefault();
      if (!uploadInput.files.length) {
        showUploadPrediction({ message: 'Please choose an image first.' }, true);
        return;
      }
      const data = new FormData(uploadForm);
      const button = uploadForm.querySelector('button');
      button.disabled = true;
      uploadInput.disabled = true;
      showUploadPrediction({ message: 'Predicting uploaded image...' });
      try {
        const response = await fetch('/predict', { method: 'POST', body: data });
        const prediction = await response.json();
        if (!response.ok) throw new Error(prediction.error || 'Prediction failed.');
        showUploadPrediction({ ...prediction, message: 'Prediction complete.' });
      } catch (error) {
        showUploadPrediction({ message: error.message || 'Could not connect to the server.' }, true);
      } finally {
        button.disabled = false;
        uploadInput.disabled = false;
      }
    });

    const form = document.getElementById('settings-form');
    const status = document.getElementById('settings-status');
    const letter = document.getElementById('prediction-letter');
    const confidence = document.getElementById('prediction-confidence');
    const predictionStatus = document.getElementById('prediction-status');
    let streamFailed = false;
    function showPrediction(data) {
      letter.textContent = data.letter || '—';
      confidence.textContent = data.confidence == null
        ? 'Confidence: —' : `Confidence: ${data.confidence.toFixed(2)}%`;
      if (predictionStatus.textContent !== data.message) {
        predictionStatus.textContent = data.message;
      }
    }
    document.getElementById('video-feed').addEventListener('error', (event) => {
      streamFailed = true;
      event.target.hidden = true;
      document.getElementById('camera-error').hidden = false;
      showPrediction({ message: 'Webcam unavailable. Check the error below and refresh.' });
    });
    async function refreshPrediction() {
      if (streamFailed) return;
      try {
        const response = await fetch('/prediction', { cache: 'no-store' });
        if (!response.ok) throw new Error('Could not read prediction.');
        const data = await response.json();
        if (!streamFailed) showPrediction(data);
      } catch (error) {
        if (!streamFailed) showPrediction({ message: 'Connection lost. Check the server and refresh.' });
      } finally {
        if (!streamFailed) setTimeout(refreshPrediction, 250);
      }
    }
    refreshPrediction();
    for (const [inputId, outputId, unit] of [
      ['box-size', 'box-value', ' px'],
      ['prediction-fps', 'prediction-value', ' / second'],
      ['video-fps', 'video-value', ' fps']
    ]) {
      const input = document.getElementById(inputId);
      input.addEventListener('input', () => {
        document.getElementById(outputId).textContent = input.value + unit;
      });
    }
    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      const button = form.querySelector('button');
      button.disabled = true;
      status.textContent = 'Applying settings...';
      try {
        const settings = Object.fromEntries(
          Array.from(new FormData(form), ([key, value]) => [key, Number(value)])
        );
        const response = await fetch('/settings', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(settings)
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || 'Could not apply settings.');
        status.textContent = 'Settings applied to the live feed.';
      } catch (error) {
        status.textContent = error.message;
      } finally {
        button.disabled = false;
      }
    });
  </script>
</body>
</html>
"""


def jpeg_part(frame):
    success, encoded = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 75])
    if not success:
        raise RuntimeError("Could not encode a webcam frame.")
    return (
        b"--frame\r\nContent-Type: image/jpeg\r\n\r\n"
        + encoded.tobytes()
        + b"\r\n"
    )


def error_frame(message):
    frame = np.zeros((FRAME_HEIGHT, FRAME_WIDTH, 3), dtype=np.uint8)
    cv2.putText(frame, message, (20, 220), cv2.FONT_HERSHEY_SIMPLEX,
                0.65, (80, 80, 255), 2, cv2.LINE_AA)
    return frame


def predict_crop(crop):
    resized = cv2.resize(crop, (128, 128))
    rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
    # Raw 0-255 pixels only. Never divide by 255 here.
    batch = np.expand_dims(rgb.astype(np.float32), axis=0)
    # Webcam and upload requests share one model; serialize inference calls.
    with model_lock:
        probabilities = model.predict(batch, verbose=0)[0]
    index = int(np.argmax(probabilities))
    confidence = float(probabilities[index]) * 100
    return {"letter": LETTERS[index], "confidence": round(confidence, 2)}


def clear_prediction(status, message):
    with settings_lock:
        prediction_state.update(letter=None, confidence=None, status=status, message=message)


def generate_frames(camera, frame):
    worker = ThreadPoolExecutor(max_workers=1)
    pending = None
    pending_size = None
    previous_size = None
    next_prediction = 0.0
    try:
        while True:
            frame_start = monotonic()
            with settings_lock:
                current = settings.copy()
                if current["box_size"] != previous_size:
                    prediction_state.update(
                        letter=None, confidence=None, status="waiting",
                        message="Position your hand inside the square. Waiting for a prediction...",
                    )
            size = current["box_size"]
            x1 = (FRAME_WIDTH - size) // 2
            y1 = (FRAME_HEIGHT - size) // 2
            x2, y2 = x1 + size, y1 + size
            # Normalize display dimensions so the rectangle stays at fixed coordinates.
            frame = cv2.resize(frame, (FRAME_WIDTH, FRAME_HEIGHT))
            if size != previous_size:
                previous_size = size
                next_prediction = 0.0
            if pending is not None and pending.done():
                result = pending.result()
                with settings_lock:
                    # Settings may change while inference is running.
                    if pending_size == settings["box_size"]:
                        prediction_state.update(
                            **result, status="live", message="Latest completed prediction",
                        )
                pending = None
            if pending is None and frame_start >= next_prediction:
                # Copy BEFORE drawing; the worker owns this crop independently.
                crop = frame[y1:y2, x1:x2].copy()
                pending = worker.submit(predict_crop, crop)
                pending_size = size
                next_prediction = frame_start + 1.0 / current["prediction_fps"]

            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
            yield jpeg_part(frame)
            # Pace the stream rather than using CPU to encode unnecessary frames.
            sleep(max(0.0, 1.0 / current["video_fps"] - (monotonic() - frame_start)))

            success, frame = camera.read()
            if not success or frame is None:
                clear_prediction("error", "Webcam stopped. Check the connection and refresh.")
                yield jpeg_part(error_frame("Webcam stopped. Check connection and refresh."))
                break
    except Exception:
        app.logger.exception("Webcam stream failed")
        clear_prediction("error", "Stream failed. Check the server log and refresh.")
        yield jpeg_part(error_frame("Stream failed. Check server log and refresh."))
    finally:
        # Also runs when the browser disconnects or the generator is closed.
        camera.release()
        try:
            worker.shutdown(wait=True, cancel_futures=True)
        finally:
            with settings_lock:
                if prediction_state["status"] != "error":
                    prediction_state.update(
                        letter=None, confidence=None, status="idle",
                        message="Webcam stream closed. Refresh the page to restart.",
                    )
            camera_lock.release()


@app.get("/")
def index():
    with settings_lock:
        current = settings.copy()
    return render_template_string(HTML, **current)


@app.post("/predict")
def predict_upload():
    uploaded = request.files.get("image")
    if uploaded is None or not uploaded.filename:
        return jsonify(error="Please upload an image using the 'image' file field."), 400
    try:
        encoded = np.frombuffer(uploaded.read(), dtype=np.uint8)
        # IMREAD_COLOR ensures three BGR channels, also for grayscale/RGBA files.
        image = cv2.imdecode(encoded, cv2.IMREAD_COLOR) if encoded.size else None
    except cv2.error:
        image = None
    if image is None:
        return jsonify(error="The file is not a readable image. Try a PNG or JPEG photo."), 400
    try:
        # Same preprocessing as webcam crops, but use the entire uploaded image.
        return jsonify(predict_crop(image))
    except Exception:
        app.logger.exception("Uploaded image prediction failed")
        return jsonify(error="Prediction failed. Check the server log for details."), 500


@app.get("/prediction")
def current_prediction():
    with settings_lock:
        current = prediction_state.copy()
    response = jsonify(current)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.post("/settings")
def update_settings():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Send settings as a JSON object."), 400
    limits = {"box_size": (160, 400), "prediction_fps": (1, 10), "video_fps": (10, 30)}
    for name, (minimum, maximum) in limits.items():
        value = data.get(name)
        if type(value) is not int or not minimum <= value <= maximum:
            return jsonify(error=f"{name} must be an integer from {minimum} to {maximum}."), 400
    if data["box_size"] % 20:
        return jsonify(error="Box size must use 20-pixel increments."), 400
    with settings_lock:
        if data["box_size"] != settings["box_size"]:
            prediction_state.update(
                letter=None, confidence=None, status="waiting" if camera_lock.locked() else "idle",
                message="Box size changed. Waiting for a new prediction.",
            )
        settings.update({name: data[name] for name in limits})
        current = settings.copy()
    return jsonify(current)


@app.get("/video_feed")
def video_feed():
    if not camera_lock.acquire(blocking=False):
        return Response("Webcam is already in use by another stream. Close that tab and retry.",
                        status=503, mimetype="text/plain")

    camera = None
    try:
        camera = cv2.VideoCapture(0)
        if not camera.isOpened():
            raise RuntimeError("Could not open webcam 0. Connect a camera and close other camera apps.")
        camera.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_WIDTH)
        camera.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_HEIGHT)
        camera.set(cv2.CAP_PROP_FPS, 30)
        success, first_frame = camera.read()
        if not success or first_frame is None:
            raise RuntimeError("Webcam opened but returned no image. Check camera access and retry.")
    except Exception as error:
        if camera is not None:
            camera.release()
        camera_lock.release()
        app.logger.warning("Webcam unavailable: %s", error)
        clear_prediction("error", f"Webcam unavailable: {error}")
        return Response(f"Webcam unavailable: {error}", status=503, mimetype="text/plain")

    clear_prediction("waiting", "Webcam connected. Waiting for a prediction...")
    return Response(generate_frames(camera, first_frame),
                    mimetype="multipart/x-mixed-replace; boundary=frame",
                    headers={"Cache-Control": "no-store"})


if __name__ == "__main__":
    # Disable the reloader to avoid loading the model in a second process.
    app.run(host="127.0.0.1", port=5000, debug=False, threaded=True, use_reloader=False)
