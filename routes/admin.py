from flask import Blueprint, request, jsonify, current_app
from flask_bcrypt import Bcrypt, check_password_hash
from flask_mail import Message
from database import User, Recommendations, Admin, Client
from extensions import mail

admin_bp = Blueprint('admin', __name__)
bcrypt = Bcrypt()

@admin_bp.route('/createAdmin', methods=['POST'])
def createAdmin():
    data = request.get_json(force=True)
    if not data or not isinstance(data, dict):
        return jsonify({'message': 'Invalid JSON data', 'status': 'error'}), 400

    if not data.get('name') or not data.get('email') or not data.get('password'):
        return jsonify({'message': 'Missing required fields', 'status': 'error'}), 400
    
    if User.objects(email=data['email']).first():
        return jsonify({'message': 'Email already exists', 'status': 'error'}), 409

    # Hash password and save user
    hashed_password = bcrypt.generate_password_hash(data['password']).decode('utf-8')
    new_user = User( name=data['name'], email=data['email'].lower(), password=hashed_password, role="admin")
    new_admin = Admin( email=data['email'].lower(), role="admin")
    try:
        new_user.save()  # Save the user using MongoEngine's save method
        new_admin.save()  # Save the admin using MongoEngine's save method
        return jsonify({'message': 'User registered successfully', 'status': 'success', 'user_id': str(new_user.id)}), 201
    except Exception as e:
        print("Error:", str(e))  # Debugging line
        return jsonify({'message': 'Server error', 'status': 'error'}), 500

@admin_bp.route('/dashboardStats', methods=['GET'])
def get_dashboard_stats():
    try:
        # Count all Clients 
        total_clients = Client.objects().count()
        # Count total predictions from all users
        total_predictions = 0
        users = Client.objects()  # Exclude admins if desired
        for user in users:
            total_predictions += len(user.history)

        return jsonify({
            'total_users': total_clients,
            'total_predictions': total_predictions
        }), 200

    except Exception as e:
        print("Error in /dashboardStats:", str(e))
        return jsonify({'message': 'Server error', 'status': 'error'}), 500

@admin_bp.route('/clients', methods=['GET'])
def get_all_clients():
    try:
        clients = Client.objects()
        client_list = []

        for client in clients:
            # Find the matching User object by email
            user = User.objects(email=client.email, role="client").first()
            if not user:
                continue  # Skip if no matching user found

            history_list = [
                {
                    'filename': h.filename,
                    'prediction': h.prediction,
                    'confidence': h.confidence,
                    'timestamp': h.timestamp.isoformat() if h.timestamp else None,
                    'recommendation': h.recommendation
                }
                for h in client.history
            ]

            client_data = {
                'id': str(user.id),
                'name': user.name,
                'email': user.email,
                'age': user.age,
                'gender': user.gender,
                'profile_picture': user.profile_picture,
                'history': history_list,
            }

            client_list.append(client_data)

        return jsonify({'clients': client_list}), 200

    except Exception as e:
        print("Error in /clients:", str(e))
        return jsonify({'message': 'Server error', 'status': 'error'}), 500

from traceback import print_exc

@admin_bp.route('/deleteClient/<userId>', methods=['DELETE'])
def delete_client(userId):
    try:
        # Find the User document with role 'client'
        user = User.objects(id=userId, role="client").first()
        print(user)
        if not user:
            return jsonify({'message': 'User not found', 'status': 'error'}), 404

        # Find the associated Client document by email
        client = Client.objects(email=user.email).first()
        if not client:
            return jsonify({'message': 'Client not found', 'status': 'error'}), 404

        # Delete both documents
        client.delete()
        user.delete()

        return jsonify({'message': 'User deleted successfully', 'status': 'success'}), 200

    except Exception as e:
        print("Error in /deleteClient:", str(e))
        print_exc()  # Print full traceback
        return jsonify({'message': 'Server error', 'status': 'error'}), 500

# GET: /getRecommendations
@admin_bp.route('/getRecommendations', methods=['GET'])
def get_recommendations():
    try:
        recs = Recommendations.objects()
        response = {rec.state: rec.recommendation for rec in recs}
        return jsonify(response), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# PUT: /editRecommendations
@admin_bp.route('/editRecommendations', methods=['PUT'])
def edit_recommendations():
    try:
        data = request.json
        expected_states = ['glaucoma', 'diabetic_retinopathy', 'cataract', 'normal']

        for state in expected_states:
            if state in data:
                Recommendations.objects(state=state).update_one(
                    set__recommendation=data[state],
                    upsert=True  # Create if not exist
                )

        return jsonify({'message': 'Recommendations updated successfully'}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500