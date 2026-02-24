"""
AI-powered image classification for automatic complaint categorization.
Uses MobileNetV2 pre-trained model to detect objects and map them to complaint categories.
"""

import os
from PIL import Image
import io

# Suppress TensorFlow warnings
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '2'

# Global model cache
_model = None
_decode_predictions = None

# Mapping of ImageNet labels to complaint categories
LABEL_TO_CATEGORY = {
    # Classroom related
    'desk': 'classroom',
    'table': 'classroom',
    'chair': 'classroom',
    'bench': 'classroom',
    'blackboard': 'classroom',
    'whiteboard': 'classroom',
    'monitor': 'classroom',
    'projector': 'classroom',
    'laptop': 'classroom',
    'notebook': 'classroom',
    'pencil_box': 'classroom',
    'fountain_pen': 'classroom',
    'ballpoint': 'classroom',
    'desk_lamp': 'classroom',
    'light_bulb': 'classroom',
    'window_shade': 'classroom',
    'screen': 'classroom',
    'television': 'classroom',
    'file': 'classroom',
    'binder': 'classroom',
    'envelope': 'classroom',
    'book_jacket': 'classroom',
    
    # Garbage related
    'garbage': 'garbage',
    'trash': 'garbage',
    'garbage_can': 'garbage',
    'ashcan': 'garbage',
    'trash_can': 'garbage',
    'plastic_bag': 'garbage',
    'paper_towel': 'garbage',
    'cardboard': 'garbage',
    'carton': 'garbage',
    'shopping_cart': 'garbage',
    'packet': 'garbage',
    'pop_bottle': 'garbage',
    'water_bottle': 'garbage',
    'wine_bottle': 'garbage',
    'beer_bottle': 'garbage',
    'can': 'garbage',
    'paper': 'garbage',
    'newspaper': 'garbage',
    'tissue': 'garbage',
    'diaper': 'garbage',
    'banana': 'garbage',
    'orange': 'garbage',
    'lemon': 'garbage',
    'apple': 'garbage',
    'food': 'garbage',
    'plate': 'garbage',
    'cup': 'garbage',
    'coffee_mug': 'garbage',
    'plastic': 'garbage',
    
    # Ground related
    'lawn_mower': 'ground',
    'grass': 'ground',
    'golf_ball': 'ground',
    'tennis_ball': 'ground',
    'soccer_ball': 'ground',
    'basketball': 'ground',
    'volleyball': 'ground',
    'football': 'ground',
    'baseball': 'ground',
    'cricket_ball': 'ground',
    'rugby_ball': 'ground',
    'playground': 'ground',
    'park_bench': 'ground',
    'manhole_cover': 'ground',
    'pavement': 'ground',
    'stone_wall': 'ground',
    'chain_link_fence': 'ground',
    'picket_fence': 'ground',
    'flagpole': 'ground',
    'pole': 'ground',
    'tree': 'ground',
    'flower': 'ground',
    'pot': 'ground',
    'garden': 'ground',
    
    # Water issue related
    'fountain': 'water_issue',
    'water_tower': 'water_issue',
    'water_jug': 'water_issue',
    'faucet': 'water_issue',
    'tap': 'water_issue',
    'shower_curtain': 'water_issue',
    'bathtub': 'water_issue',
    'pool_table': 'water_issue',
    'swimming_trunks': 'water_issue',
    'bucket': 'water_issue',
    'pail': 'water_issue',
    'dam': 'water_issue',
    'cistern': 'water_issue',
    'washbasin': 'water_issue',
    'sink': 'water_issue',
    'water_cooler': 'water_issue',
    'drinking_fountain': 'water_issue',
    'pipe': 'water_issue',
    'plunger': 'water_issue',
    'watering_can': 'water_issue',
    'rain_barrel': 'water_issue',
    
    # Restroom related
    'toilet_seat': 'restroom',
    'toilet_tissue': 'restroom',
    'toilet_paper': 'restroom',
    'plunger': 'restroom',
    'washbasin': 'restroom',
    'soap_dispenser': 'restroom',
    'hand_blower': 'restroom',
    'medicine_chest': 'restroom',
    'shower_cap': 'restroom',
    'shower_curtain': 'restroom',
    'bath_towel': 'restroom',
    'mirror': 'restroom',
    'tile': 'restroom',
    'bidet': 'restroom',
    'urinal': 'restroom',
    
    # Staff room related  
    'coffee_maker': 'staff_room',
    'coffeepot': 'staff_room',
    'espresso_maker': 'staff_room',
    'microwave': 'staff_room',
    'refrigerator': 'staff_room',
    'toaster': 'staff_room',
    'dining_table': 'staff_room',
    'couch': 'staff_room',
    'sofa': 'staff_room',
    'rocking_chair': 'staff_room',
    'locker': 'staff_room',
    'filing_cabinet': 'staff_room',
    'safe': 'staff_room',
    'wardrobe': 'staff_room',
    'bookcase': 'staff_room',
    'bookshelf': 'staff_room',
    'printer': 'staff_room',
    'photocopier': 'staff_room',
    'typewriter': 'staff_room',
    'computer': 'staff_room',
    'keyboard': 'staff_room',
    'mouse': 'staff_room',
    'office': 'staff_room',
}

# Keywords for text-based detection (fallback)
KEYWORDS_TO_CATEGORY = {
    'classroom': ['desk', 'chair', 'board', 'projector', 'bench', 'fan', 'light', 'bulb', 'tube', 'window', 'door', 'cabinet'],
    'garbage': ['trash', 'garbage', 'waste', 'litter', 'dustbin', 'bin', 'bottle', 'plastic', 'paper', 'dirty', 'mess'],
    'ground': ['ground', 'field', 'grass', 'playground', 'court', 'track', 'garden', 'tree', 'fence', 'gate', 'parking'],
    'water_issue': ['water', 'tap', 'pipe', 'leak', 'drainage', 'flood', 'tank', 'cooler', 'fountain', 'wet', 'puddle'],
    'restroom': ['toilet', 'bathroom', 'restroom', 'washroom', 'urinal', 'sink', 'mirror', 'flush', 'tile'],
    'staff_room': ['staff', 'office', 'computer', 'printer', 'cabinet', 'locker', 'refrigerator', 'microwave', 'coffee'],
}


def get_model():
    """Load and cache the MobileNetV2 model."""
    global _model, _decode_predictions
    
    if _model is None:
        try:
            from tensorflow.keras.applications import MobileNetV2
            from tensorflow.keras.applications.mobilenet_v2 import decode_predictions, preprocess_input
            
            _model = MobileNetV2(weights='imagenet', include_top=True)
            _decode_predictions = decode_predictions
            print("✅ MobileNetV2 model loaded successfully")
        except ImportError:
            print("⚠️ TensorFlow not installed. Using fallback classification.")
            return None, None
        except Exception as e:
            print(f"⚠️ Error loading model: {e}")
            return None, None
    
    return _model, _decode_predictions


def preprocess_image(image_file, target_size=(224, 224)):
    """Preprocess image for MobileNetV2."""
    try:
        # Reset file pointer
        image_file.seek(0)
        
        # Open and convert image
        img = Image.open(image_file)
        img = img.convert('RGB')
        img = img.resize(target_size, Image.Resampling.LANCZOS)
        
        # Convert to numpy array
        import numpy as np
        img_array = np.array(img)
        img_array = np.expand_dims(img_array, axis=0)
        
        # Preprocess for MobileNetV2
        from tensorflow.keras.applications.mobilenet_v2 import preprocess_input
        img_array = preprocess_input(img_array)
        
        # Reset file pointer for further use
        image_file.seek(0)
        
        return img_array
    except Exception as e:
        print(f"Error preprocessing image: {e}")
        return None


def classify_image(image_file):
    """
    Classify an image and return the predicted complaint category.
    
    Args:
        image_file: Django UploadedFile or file-like object
        
    Returns:
        tuple: (category, confidence, detected_labels)
    """
    model, decode_predictions = get_model()
    
    if model is None:
        # Fallback: return default category
        return 'classroom', 0.0, ['Model not available']
    
    try:
        # Preprocess image
        img_array = preprocess_image(image_file)
        if img_array is None:
            return 'classroom', 0.0, ['Image preprocessing failed']
        
        # Make prediction
        predictions = model.predict(img_array, verbose=0)
        decoded = decode_predictions(predictions, top=10)[0]
        
        # Extract labels and find matching category
        detected_labels = []
        category_scores = {
            'classroom': 0,
            'garbage': 0,
            'ground': 0,
            'water_issue': 0,
            'restroom': 0,
            'staff_room': 0,
        }
        
        for _, label, score in decoded:
            detected_labels.append(f"{label}: {score:.2%}")
            label_lower = label.lower().replace('_', ' ')
            
            # Check direct mapping
            for key, cat in LABEL_TO_CATEGORY.items():
                if key.lower() in label_lower or label_lower in key.lower():
                    category_scores[cat] += score
                    break
        
        # Find best category
        best_category = max(category_scores, key=category_scores.get)
        best_score = category_scores[best_category]
        
        # If no strong match, default to classroom
        if best_score < 0.05:
            return 'classroom', best_score, detected_labels
        
        return best_category, best_score, detected_labels
        
    except Exception as e:
        print(f"Classification error: {e}")
        return 'classroom', 0.0, [f'Error: {str(e)}']


def classify_from_description(description):
    """
    Classify category based on text description as fallback.
    
    Args:
        description: Text description of the complaint
        
    Returns:
        str: Predicted category
    """
    if not description:
        return None
    
    description_lower = description.lower()
    scores = {cat: 0 for cat in KEYWORDS_TO_CATEGORY}
    
    for category, keywords in KEYWORDS_TO_CATEGORY.items():
        for keyword in keywords:
            if keyword in description_lower:
                scores[category] += 1
    
    best_category = max(scores, key=scores.get)
    if scores[best_category] > 0:
        return best_category
    
    return None


def auto_categorize(image_file=None, description=None):
    """
    Auto-categorize a complaint based on image and/or description.
    
    Args:
        image_file: Optional uploaded image file
        description: Optional text description
        
    Returns:
        dict: {category, confidence, method, details}
    """
    result = {
        'category': None,
        'confidence': 0.0,
        'method': 'none',
        'details': []
    }
    
    # Try image classification first
    if image_file:
        category, confidence, labels = classify_image(image_file)
        if confidence > 0.05:
            result['category'] = category
            result['confidence'] = confidence
            result['method'] = 'image_ai'
            result['details'] = labels
            return result
    
    # Try text-based classification as fallback
    if description:
        category = classify_from_description(description)
        if category:
            result['category'] = category
            result['confidence'] = 0.5  # Medium confidence for text-based
            result['method'] = 'text_analysis'
            result['details'] = ['Based on description keywords']
            return result
    
    # Default
    result['category'] = 'classroom'
    result['confidence'] = 0.1
    result['method'] = 'default'
    result['details'] = ['No strong indicators found']
    
    return result
