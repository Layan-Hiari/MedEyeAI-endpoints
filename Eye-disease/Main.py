import numpy as np
import tensorflow as tf
from tensorflow.keras.preprocessing import image

model = tf.keras.models.load_model('Fine_Tuned_EfficientNetV2B0.h5', compile = False)  # Load trained model
class_names = ['cataract', 'diabetic_retinopathy', 'glaucoma', 'normal']  # Define class names

# Function to make a prediction
def predict(img_path, model, class_names, img_size=(256, 256)):
    img = image.load_img(img_path, target_size=img_size)  # Load image
    img_array = image.img_to_array(img)  # Convert to array
    img_array = np.expand_dims(img_array, axis=0)  # Add batch dimension

    # Get predictions
    predictions = model.predict(img_array)  
    # Get predicted index
    predicted_class = np.argmax(predictions[0])  
    # Get confidence score
    confidence = round(100 * np.max(predictions[0]), 2)  

    return class_names[predicted_class], confidence

img_path = input("Enter your image path")  
predicted_class, confidence = predict(img_path, model, class_names)

print(f"Predicted: {predicted_class}, Confidence: {confidence}%")