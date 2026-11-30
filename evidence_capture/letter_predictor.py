import json
import sys
from pathlib import Path

import joblib
import numpy as np
import sklearn

if sklearn.__version__ != '1.6.1':
    raise RuntimeError('Use the app .venv-letters environment (scikit-learn 1.6.1).')
bundle = Path(sys.argv[1])
model = joblib.load(bundle / 'fsl_landmark_svm.joblib')
labels = json.loads((bundle / 'labels.json').read_text(encoding='utf-8'))
assert model.n_features_in_ == 63 and labels == list('ABCDEFGHIJKLMNOPQRSTUVWXYZ')
assert model.classes_.tolist() == list(range(26))
print(json.dumps({'ready': True}), flush=True)
for line in sys.stdin:
    try:
        x = np.asarray(json.loads(line), dtype=np.float32)
        if x.shape != (63,) or not np.isfinite(x).all():
            raise ValueError('Expected 63 finite feature values.')
        label = int(model.predict(x[None])[0])
        probability = float(model.predict_proba(x[None])[0, label])
        result = {'label': labels[label], 'score': probability, 'score_type': 'Predicted-class probability'}
    except Exception as error:
        result = {'error': str(error)}
    print(json.dumps(result), flush=True)
