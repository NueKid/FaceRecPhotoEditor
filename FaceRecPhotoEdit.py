import os
import cv2
import mediapipe as mp
from PIL import Image
import numpy as np
import math

# Config
INPUT_FOLDER = "/Users/rmasters/Documents/Code/Python/TravelerHeadshots/TravelerHeadshots"
OUTPUT_FOLDER = "/Users/rmasters/Documents/Code/Python/TravelerHeadshots/TravelerHeadshots_cropped"
OUTPUT_SIZE = 500    # final square size
MARGIN_SCALE = 1.4   # enlarge crop to include margin around face
ROTATION_THRESHOLD = 5.0  # degrees, below this skip rotation
MIN_CROP_SIZE = 300  # px, don’t crop smaller than this
MIN_IMAGE_SIZE = 400 # px, don’t zoom if image is tiny

os.makedirs(OUTPUT_FOLDER, exist_ok=True)

# Mediapipe setup
mp_face_mesh = mp.solutions.face_mesh

def rotate_image(img_cv, angle, center=None, scale=1.0):
    (h, w) = img_cv.shape[:2]
    if center is None:
        center = (w // 2, h // 2)
    M = cv2.getRotationMatrix2D(center, angle, scale)
    return cv2.warpAffine(img_cv, M, (w, h), flags=cv2.INTER_LINEAR)

def crop_face_mediapipe(image_path, output_path, output_size=500, margin_scale=1.4):
    img_cv = cv2.imread(image_path)
    if img_cv is None:
        print(f"Could not read {image_path}")
        return False

    h, w, _ = img_cv.shape

    # Skip if the whole image is too small
    if min(h, w) < MIN_IMAGE_SIZE:
        print(f"{image_path} too small, resizing full image.")
        pil_img = Image.fromarray(cv2.cvtColor(img_cv, cv2.COLOR_BGR2RGB)).resize(
            (output_size, output_size), Image.LANCZOS
        )
        pil_img.save(output_path)
        return False

    img_rgb = cv2.cvtColor(img_cv, cv2.COLOR_BGR2RGB)

    with mp_face_mesh.FaceMesh(
        static_image_mode=True,
        max_num_faces=1,
        refine_landmarks=True,
        min_detection_confidence=0.5
    ) as face_mesh:

        results = face_mesh.process(img_rgb)
        if not results.multi_face_landmarks:
            print(f"No face detected in {image_path}, resizing original.")
            pil_img = Image.fromarray(img_rgb).resize((output_size, output_size), Image.LANCZOS)
            pil_img.save(output_path)
            return False

        # Landmarks
        landmarks = results.multi_face_landmarks[0].landmark
        LEFT_EYE_IDX, RIGHT_EYE_IDX = 33, 263
        lx, ly = int(landmarks[LEFT_EYE_IDX].x * w), int(landmarks[LEFT_EYE_IDX].y * h)
        rx, ry = int(landmarks[RIGHT_EYE_IDX].x * w), int(landmarks[RIGHT_EYE_IDX].y * h)

        # Eye tilt angle
        dx, dy = rx - lx, ry - ly
        angle = math.degrees(math.atan2(dy, dx))

        # Rotate only if significant
        if abs(angle) > ROTATION_THRESHOLD:
            rotated_img = rotate_image(img_cv, angle, center=(w // 2, h // 2))
            used_angle = angle
        else:
            rotated_img = img_cv
            used_angle = 0

        # Re-run detection after rotation
        img_rgb_rot = cv2.cvtColor(rotated_img, cv2.COLOR_BGR2RGB)
        results_rot = face_mesh.process(img_rgb_rot)
        if not results_rot.multi_face_landmarks:
            print(f"Could not re-detect after rotation for {image_path}, saving unaligned.")
            pil_img = Image.fromarray(cv2.cvtColor(rotated_img, cv2.COLOR_BGR2RGB)).resize(
                (output_size, output_size), Image.LANCZOS
            )
            pil_img.save(output_path)
            return False

        landmarks_rot = results_rot.multi_face_landmarks[0].landmark
        xs = [int(pt.x * w) for pt in landmarks_rot]
        ys = [int(pt.y * h) for pt in landmarks_rot]
        x1, x2 = max(0, min(xs)), min(w, max(xs))
        y1, y2 = max(0, min(ys)), min(h, max(ys))

        face_w, face_h = x2 - x1, y2 - y1

        # Crop size with margin
        crop_size = int(max(face_w, face_h) * margin_scale)
        if crop_size < MIN_CROP_SIZE:
            crop_size = max(face_w, face_h)  # no margin if too small

        cx, cy = x1 + face_w // 2, y1 + face_h // 2
        nx1 = max(0, cx - crop_size // 2)
        ny1 = max(0, cy - crop_size // 2)
        nx2 = min(w, nx1 + crop_size)
        ny2 = min(h, ny1 + crop_size)

        # Force square crop
        crop_w, crop_h = nx2 - nx1, ny2 - ny1
        if crop_w != crop_h:
            max_dim = max(crop_w, crop_h)
            nx2 = min(w, nx1 + max_dim)
            ny2 = min(h, ny1 + max_dim)

        cropped = rotated_img[ny1:ny2, nx1:nx2]

        # Final resize
        cropped_pil = Image.fromarray(cv2.cvtColor(cropped, cv2.COLOR_BGR2RGB))
        cropped_pil = cropped_pil.resize((output_size, output_size), Image.LANCZOS)
        cropped_pil.save(output_path)

        print(f"{image_path} -> {output_path} (rotated {used_angle:.1f}°)")
        return True

def process_images_in_folder(input_folder, output_folder, output_size=500):
    for filename in os.listdir(input_folder):
        if filename.lower().endswith((".jpg", ".jpeg", ".png")):
            in_path = os.path.join(input_folder, filename)
            out_path = os.path.join(output_folder, filename)
            crop_face_mediapipe(in_path, out_path, output_size)

if __name__ == "__main__":
    process_images_in_folder(INPUT_FOLDER, OUTPUT_FOLDER, OUTPUT_SIZE)
    print("All images processed with alignment + safeguards!")
