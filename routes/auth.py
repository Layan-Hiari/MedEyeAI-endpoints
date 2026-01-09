from flask import Blueprint, request, jsonify, current_app
from flask_bcrypt import Bcrypt, check_password_hash
from flask_mail import Message
from database import User, Client
from extensions import mail
import random

auth_bp = Blueprint('auth', __name__)
bcrypt = Bcrypt()

@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.json

    email = data.get('email', '').strip().lower()
    password = data.get('password', '')

    # Validate required fields
    if not email or not password:
        return jsonify({'message': 'Missing email or password', 'status': 'error'}), 400

    # Find user
    user = User.objects(email=email).first()

    # Check credentials
    if not user or not check_password_hash(user.password, password):
        return jsonify({'message': 'Invalid email or password', 'status': 'error'}), 401

    user_data = user.to_mongo().to_dict()
    user_data.pop('password', None)  # remove password before returning

    # Optionally convert ObjectId to string
    user_data['id'] = str(user_data.pop('_id'))
    return jsonify({
        'message': 'Login successful',
        'status': 'success',
        'user': user_data
    }), 200

@auth_bp.route('/register', methods=['POST'])
def register():
    data = request.get_json(force=True)
    if not data or not isinstance(data, dict):
        return jsonify({'message': 'Invalid JSON data', 'status': 'error'}), 400

    if not data.get('name') or not data.get('email') or not data.get('password'):
        return jsonify({'message': 'Missing required fields', 'status': 'error'}), 400
    
    if User.objects(email=data['email']).first():
        return jsonify({'message': 'Email already exists', 'status': 'error'}), 409

    # Hash password and save user
    hashed_password = bcrypt.generate_password_hash(data['password']).decode('utf-8')
    new_user = User(name=data['name'], email=data['email'].lower(), password=hashed_password, role="client")
    new_client = Client(email=data['email'].lower(), role="client")
    try:
        new_user.save()  # Save the user using MongoEngine's save method
        new_client.save()  # Save the client using MongoEngine's save method
        return jsonify({'message': 'User registered successfully', 'status': 'success', 'user_id': str(new_user.id)}), 201
    except Exception as e:
        print("Error:", str(e))  # Debugging line
        return jsonify({'message': 'Server error', 'status': 'error'}), 500

#forget password
@auth_bp.route('/forgetPassword', methods=['POST'])
def forgetPassword():
    data = request.get_json()  # Correct way to parse JSON data

    # Validate required fields
    if not data or not data.get('email') or not data.get('newPassword'):
        return jsonify({'message': 'Missing email or newPassword', 'status': 'error'}), 400

    # Find user
    user = User.objects(email=data['email'].lower()).first()
    if not user:
        return jsonify({'message': 'User not found', 'status': 'error'}), 404

    # Update password
    hashed_password = bcrypt.generate_password_hash(data['newPassword']).decode('utf-8')
    user.password = hashed_password
    user.save()

    return jsonify({'message': 'Password updated successfully', 'status': 'success'}), 200

@auth_bp.route('/sendOtp', methods=['POST'])
def send_otp():
    data = request.json
    email = data.get('email')

    # Find user
    user = User.objects(email=data['email'].lower()).first()
    if not user:
        return jsonify({'message': 'User not found', 'status': 'error'}), 404

    otp = str(random.randint(100000, 999999))

    msg = Message(
        subject='Your OTP Code',
        sender=current_app.config['MAIL_USERNAME'],  
        recipients=[email],
        body="Your OTP code is: {}".format(otp)
    )

    try:
        mail.send(msg)  
        return jsonify({'message': 'OTP sent successfully', 'otp': otp})
    except Exception as e:
        print("Mail Error:", str(e))
        return jsonify({'message': 'Failed to send OTP', 'error': str(e)}), 500
     
