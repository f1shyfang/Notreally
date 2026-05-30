from flask import Flask, request, jsonify
from flask_cors import CORS
import os
import uuid
import threading
from datetime import datetime

from db import init_db, insert_job, update_job_result, update_job_progress, get_job
from feature_extractor import extract_features
from predictor import predict_proba, load_model
import numpy as np  # type: ignore

app = Flask(__name__)
CORS(app)

# Create uploads directory if it doesn't exist
UPLOAD_FOLDER = os.environ.get('NOTREALLY_UPLOAD_DIR', 'uploads')
if not os.path.exists(UPLOAD_FOLDER):
	os.makedirs(UPLOAD_FOLDER)

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024  # 100MB max file size

# Initialize database
init_db()

# Warm the ML model into memory at startup (cached by predictor.load_model)
# so the first /api/analyze request doesn't pay the deserialize cost.
try:
	load_model()
except Exception as _warm_err:
	# Don't block boot if the model can't be loaded yet; the request handler
	# will surface a proper error.
	print(f"[startup] model warm-up skipped: {_warm_err}")

def run_analysis(job_id: str, filepath: str) -> None:
	"""Run the full analysis pipeline in a background thread, reporting progress
	to the database so the /api/results endpoint can stream it to the client."""

	def progress(stage: str, percent: int) -> None:
		try:
			update_job_progress(job_id, percent, stage)
		except Exception:
			# Progress updates are best-effort; never let them crash analysis.
			pass

	try:
		features = extract_features(filepath, progress_cb=progress)

		progress('finalizing', 95)
		vector = np.array(features.to_feature_vector(), dtype=float)
		model = load_model()
		prob_real, prob_fake = predict_proba(vector, model=model)
		authenticity_score = float(prob_real * 100.0)

		# Legacy demo fields expected by frontend dashboard
		legacy_features = {
			'blink_rate': (features.video.avg_blink_rate_per_minute if features.video else 0.0) or 0.0,
			'facial_jitter': (features.video.facial_jitter_std_dev if features.video else 0.0) or 0.0,
			'audio_mfcc_variance': (features.audio.audio_mfcc_std if features.audio else 0.0) or 0.0,
		}

		# Human-readable summary (less aggressive on jitter; require combined signals)
		blink_low = legacy_features['blink_rate'] < 8.0
		jitter_high = legacy_features['facial_jitter'] >= 0.35
		audio_synth = legacy_features['audio_mfcc_variance'] >= 0.40

		indicators = []
		if blink_low:
			indicators.append("low blink rate")
		if jitter_high:
			indicators.append("elevated facial motion jitter")
		if audio_synth:
			indicators.append("synthetic-sounding audio patterns")

		# Declare real if classifier is confident OR there are no strong indicators
		if authenticity_score >= 70.0 and len(indicators) <= 1:
			summary_text = "This appears to be a real video."
		else:
			# Flag deepfake only when multiple indicators align
			if len(indicators) >= 2 or authenticity_score < 60.0:
				reason = ", ".join(indicators) if indicators else "model confidence is low"
				summary_text = f"Potential deepfake indicators: {reason}."
			else:
				summary_text = "Signals are mixed; treat as inconclusive and review manually."

		results = {
			'authenticity_score': authenticity_score,
			'confidence': float(max(prob_real, prob_fake)),
			'probabilities': {
				'real': prob_real,
				'fake': prob_fake
			},
			'features': legacy_features,
			'summary': summary_text,
		}
		update_job_result(job_id, status='completed', results=results, progress=100, stage='completed')
	except Exception as e:
		update_job_result(job_id, status='failed', results={'error': str(e)}, progress=100, stage='failed')


@app.route('/api/analyze', methods=['POST'])
def analyze_video():
	"""Upload a video and kick off analysis in the background.

	Returns immediately with a job_id; the client polls /api/results/<job_id>
	for live progress and the final result."""
	if 'file' not in request.files:
		return jsonify({'error': 'No file provided'}), 400

	file = request.files['file']
	if file.filename == '':
		return jsonify({'error': 'No file selected'}), 400

	if not file:
		return jsonify({'error': 'No file provided'}), 400

	# Generate unique job ID
	job_id = str(uuid.uuid4())

	# Save file
	filename = f"{job_id}_{file.filename}"
	filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
	file.save(filepath)

	# Persist job in the 'processing' state and start the background worker.
	created_at = datetime.now().isoformat()
	insert_job(job_id=job_id, filename=file.filename, filepath=filepath, status='processing', created_at=created_at, progress=0, stage='queued')

	thread = threading.Thread(target=run_analysis, args=(job_id, filepath), daemon=True)
	thread.start()

	return jsonify({
		'job_id': job_id,
		'status': 'processing',
		'message': 'Video uploaded successfully'
	})

@app.route('/api/results/<job_id>', methods=['GET'])
def get_results(job_id):
	"""Get analysis results for a specific job"""
	job = get_job(job_id)
	if not job:
		return jsonify({'error': 'Job not found'}), 404
	return jsonify(job)

@app.route('/api/health', methods=['GET'])
def health_check():
	"""Health check endpoint"""
	return jsonify({'status': 'healthy', 'message': 'NotReal.ly API is running'})

@app.route('/', methods=['GET'])
def root():
	"""Root endpoint for platform health checks"""
	return jsonify({
		'status': 'ok',
		'service': 'NotReal.ly API',
		'endpoints': ['/api/health', '/api/analyze', '/api/results/<job_id>']
	})

if __name__ == '__main__':
	port = int(os.environ.get('PORT', '52513'))
	app.run(host='0.0.0.0', debug=True, port=port)
