from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from models.auth import User
from typing import Annotated
from helpers.token_helper import get_current_user
import numpy as np
import tensorflow as tf
from tensorflow.keras.preprocessing import image
import os
import uuid

disease_router = APIRouter()

# Load model once at startup
MODEL_PATH = os.path.join("ml_models", "cotton_model.h5")
model = tf.keras.models.load_model(MODEL_PATH)

# Supported classes
class_names = ["curl_virus", "fussarium_wilt", "healthy"]

IMG_SIZE = (128, 128)

@disease_router.post("/detect-disease")
async def detect_disease(
    user: Annotated[User, Depends(get_current_user)],
    user_id: str = Form(...),
    file: UploadFile = File(...)
):
    try:
        # Save uploaded file temporarily
        temp_filename = f"temp_{uuid.uuid4().hex}_{file.filename}"
        file_path = os.path.join("uploads", temp_filename)
        os.makedirs("uploads", exist_ok=True)
        with open(file_path, "wb") as f:
            f.write(await file.read())

        # Load + preprocess
        img = image.load_img(file_path, target_size=IMG_SIZE)
        img_array = image.img_to_array(img) / 255.0
        img_array = np.expand_dims(img_array, axis=0)

        # Predict
        preds = model.predict(img_array)
        predicted_class = np.argmax(preds[0])
        confidence = float(np.max(preds[0]) * 100)

        os.remove(file_path)  # clean up temp file

        if confidence < 50:
            return {
                "success": True,
                "class": "unknown",
                "confidence": confidence
            }

        return {
            "success": True,
            "class": class_names[predicted_class],
            "confidence": confidence
        }

    except Exception as error:
        raise HTTPException(status_code=500, detail=f"Server error: {error}")
