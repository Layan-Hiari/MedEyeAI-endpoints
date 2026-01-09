from flask import Blueprint, request, jsonify, send_from_directory
from flask_bcrypt import Bcrypt
from werkzeug.utils import secure_filename
from flask_mail import Message
from extensions import mail
from database import User, Client
import os


client_bp = Blueprint('client', __name__)
bcrypt = Bcrypt()

# Check if file is allowed
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@client_bp.route('/changePassword', methods=['POST'])
def changePassword():
    data = request.get_json()
    if not data:
        return jsonify({'message': 'Invalid request body', 'status': 'error'}), 400

    email = data.get('email', '').lower()
    current_password = data.get('currentPassword')
    new_password = data.get('newPassword')

    if not email or not current_password or not new_password:
        return jsonify({'message': 'Missing email, old password, or new password', 'status': 'error'}), 400

    user = User.objects(email=email).first()

    if not user or not bcrypt.check_password_hash(user.password, current_password):
        return jsonify({'message': 'Invalid email or password', 'status': 'error'}), 401

    hashed_password = bcrypt.generate_password_hash(new_password).decode('utf-8')
    user.update(set__password=hashed_password)

    return jsonify({'message': 'Password changed successfully', 'status': 'success'}), 200

@client_bp.route('/getHistory', methods=['GET'])
def getHistory():
    email = request.args.get('email', '').lower()

    if not email:
        return jsonify({'message': 'Missing email', 'status': 'error'}), 400

    user = Client.objects(email=email).first()
    if not user:
        return jsonify({'message': 'User not found', 'status': 'error'}), 404

    # Return a simple response without tokens
    return jsonify({
        'message': 'History retrieved successfully',
        'status': 'success',
        'history': [  # Manually serialize each history entry
            {
                'filename': h.filename,
                'prediction': h.prediction,
                'confidence': h.confidence,
                'recommendation': h.recommendation,
                'timestamp': h.timestamp.isoformat() if h.timestamp else None
            } for h in user.history
        ]
    }), 200

@client_bp.route('/editProfile', methods=['PUT'])
def editProfile():
    email = request.form.get('email', '').lower()
    if not email:
        return jsonify({'message': 'Missing email', 'status': 'error'}), 400

    user = User.objects(email=email).first()
    if not user:
        return jsonify({'message': 'User not found', 'status': 'error'}), 404

    # Collect optional fields
    name = request.form.get('name')
    age = request.form.get('age')
    gender = request.form.get('gender')

    update_fields = {}

    if name:
        update_fields['set__name'] = name

    if age:
        try:
            update_fields['set__age'] = int(age)
        except ValueError:
            return jsonify({'message': 'Invalid age value', 'status': 'error'}), 400

    if gender:
        update_fields['set__gender'] = gender

    file = request.files.get('picture')
    # ✅ If new picture uploaded
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        unique_filename = f"{user.email}_{filename}"
        file_path = os.path.join(UPLOAD_FOLDER, unique_filename)

        # Delete old picture if it exists
        if user.profile_picture:
            old_path = os.path.join(UPLOAD_FOLDER, user.profile_picture)
            if os.path.exists(old_path):
                try:
                    os.remove(old_path)
                except Exception as e:
                    return jsonify({'error': f'Failed to delete old picture: {str(e)}'}), 500

        try:
            file.save(file_path)
            update_fields['set__profile_picture'] = unique_filename
        except Exception as e:
            return jsonify({'error': f'File upload failed: {str(e)}'}), 500
        
    # ✅ If removePicture is true (delete current image)
    else:
        if user.profile_picture:
            old_path = os.path.join(UPLOAD_FOLDER, user.profile_picture)
            if os.path.exists(old_path):
                try:
                    os.remove(old_path)
                except Exception as e:
                    return jsonify({'error': f'Failed to delete picture: {str(e)}'}), 500
            update_fields['set__profile_picture'] = ''

    # ✅ No update case
    if not update_fields:
        return jsonify({'message': 'No valid fields to update', 'status': 'error'}), 400

    try:
        user.update(**update_fields)
    except Exception as e:
        return jsonify({'error': f'Failed to update user: {str(e)}'}), 500

    return jsonify({'message': 'Profile updated successfully', 'status': 'success'}), 200

@client_bp.route('/profilePicture/<filename>')
def serve_image(filename):
    try:
        return send_from_directory(UPLOAD_FOLDER, filename)
    except FileNotFoundError:
        return jsonify({'error': 'File not found'}), 404

@client_bp.route('/getUserById', methods=['GET'])
def get_user_by_id():
    user_id = request.args.get('id', '').strip()
    
    if not user_id:
        return jsonify({'message': 'Missing ID', 'status': 'error'}), 400

    user = User.objects(id=user_id).first()
    
    if not user:
        return jsonify({'message': 'User not found', 'status': 'error'}), 404

    client = Client.objects(email=user.email).first()
    if not client:
        return jsonify({'message': 'Client not found', 'status': 'error'}), 404
    return jsonify({
        'id': str(user.id),
        'name': user.name,
        'email': user.email,
        'age': user.age,
        'gender': user.gender,
        'profile_picture': user.profile_picture,
        'history': [ 
            {
                'filename': h.filename,
                'prediction': h.prediction,
                'confidence': h.confidence,
                'timestamp': h.timestamp.isoformat() if h.timestamp else None
            } for h in client.history
        ]
    }), 200

@client_bp.route('/contact', methods=['POST'])
def contact():
    data = request.get_json()

    if not data:
        return jsonify({'message': 'Missing data', 'status': 'error'}), 400

    name = data.get('name')
    email = data.get('email')
    message_content = data.get('message')

    if not name or not email or not message_content:
        return jsonify({'message': 'All fields are required', 'status': 'error'}), 400

    try:
        msg = Message(
            subject=f"Contact Form Message from {name}",
            sender=email,
            recipients=["medeyeai@gmail.com"],
            body=f"From: {name} <{email}>\n\nMessage:\n{message_content}"
        )
        mail.send(msg)

        return jsonify({'message': 'Message sent successfully', 'status': 'success'}), 200

    except Exception as e:
        return jsonify({'message': f'Failed to send message: {str(e)}', 'status': 'error'}), 500    

# Upload folder config
UPLOAD_FOLDER = os.path.join(os.getcwd(), 'profilePicture')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg'}
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
# Serve uploaded image
def serve_image(filename):
    try:
        return send_from_directory(UPLOAD_FOLDER, filename)
    except FileNotFoundError:
        return jsonify({'error': 'File not found'}), 404
