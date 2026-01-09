import os
import uuid
import numpy as np
import tensorflow as tf
from flask import Blueprint, request, jsonify, send_from_directory
from tensorflow.keras.preprocessing import image
from werkzeug.utils import secure_filename
import traceback
from database import User, PredictionHistory, Recommendations, Client  # Assuming same file or imported correctly

# Load model and define classes
MODEL_PATH = os.path.join(os.path.dirname(__file__), '..', 'Eye-disease', 'Fine_Tuned_EfficientNetV2B0.h5')
model = tf.keras.models.load_model(MODEL_PATH, compile=False)
class_names = ['cataract', 'diabetic_retinopathy', 'glaucoma', 'normal']

# Blueprint setup
images_bp = Blueprint('images', __name__)

# Upload folder config
UPLOAD_FOLDER = os.path.join(os.getcwd(), 'uploads')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Check if file is allowed
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Prediction function
def predict(img_path, model, class_names, img_size=(256, 256)):
    img = image.load_img(img_path, target_size=img_size)
    img_array = image.img_to_array(img)
    img_array = np.expand_dims(img_array, axis=0)
    predictions = model.predict(img_array)
    predicted_class = np.argmax(predictions[0])
    confidence = round(100 * np.max(predictions[0]), 2)
    return class_names[predicted_class], confidence

# Upload endpoint
@images_bp.route('/upload', methods=['POST'])
def upload_image():
    if 'image' not in request.files:
        return jsonify({'error': 'No image part in the request'}), 400
    user_id = request.form.get('userId')  # Get userId from form-data
    if not user_id:
        return jsonify({'error': 'Missing userId'}), 400
    user = User.objects(id=user_id).first()
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    client = Client.objects(email=user.email).first()

    file = request.files['image']
    if file.filename == '':
        return jsonify({'error': 'No image selected'}), 400

    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        unique_filename = f"{uuid.uuid4()}_{filename}"
        file_path = os.path.join(UPLOAD_FOLDER, unique_filename)

        try:
            file.save(file_path)
        except Exception as e:
            return jsonify({'error': f'File upload failed: {str(e)}'}), 500

        # Predict
        predicted_class, confidence = predict(file_path, model, class_names)

        # Save to MongoDB
        try:
            recommendation_obj = Recommendations.objects(state=predicted_class).first()
            recommendation_text = recommendation_obj.recommendation if recommendation_obj else "No recommendation available"

            history_entry = PredictionHistory(
                filename=unique_filename,
                prediction=predicted_class,
                confidence=f'{confidence}%',
                recommendation= recommendation_text
            )
            client.history.append(history_entry)
            client.save()
        except Exception as e:
            return jsonify({'error': f'Failed to save prediction history: {str(e)}'}), 500

        return jsonify({
            'message': 'Image uploaded and analyzed successfully',
            'filename': unique_filename,
            'prediction': predicted_class,
            'confidence': f'{confidence}%',
            'recommendation': recommendation_text,
            'path': f'/api/images/{unique_filename}'
        }), 201

    return jsonify({'error': 'File type not allowed'}), 400

# Serve uploaded image
@images_bp.route('/images/<filename>')
def serve_image(filename):
    try:
        return send_from_directory(UPLOAD_FOLDER, filename)
    except FileNotFoundError:
        return jsonify({'error': 'File not found'}), 404
