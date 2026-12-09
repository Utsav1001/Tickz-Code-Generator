import cv2
import numpy as np
from pathlib import Path
from typing import Union, Tuple, Optional
from .deruling import remove_ruling


def load_image(image_input: Union[str, Path, bytes, np.ndarray]) -> np.ndarray:
    """
    Load image from file path, bytes, or return if already a numpy array.
    Supports Windows paths with Unicode or spaces correctly.
    """
    if isinstance(image_input, np.ndarray):
        return image_input
    
    if isinstance(image_input, bytes):
        nparr = np.frombuffer(image_input, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if img is None:
            raise ValueError("Failed to decode image from byte buffer.")
        return img
    
    path_str = str(image_input)
    img = cv2.imdecode(np.fromfile(path_str, dtype=np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise FileNotFoundError(f"Could not load image from path: {path_str}")
    return img


def estimate_skew_angle(gray_image: np.ndarray, max_angle_deg: float = 30.0) -> float:
    """
    Estimate rotation/skew angle of the drawing/text using Hough Line Transform.
    """
    h, w = gray_image.shape[:2]
    
    # 1. Edge detection
    edges = cv2.Canny(gray_image, 50, 150, apertureSize=3)
    
    # 2. Detect lines via probabilistic Hough transform
    lines = cv2.HoughLinesP(
        edges,
        rho=1,
        theta=np.pi / 180,
        threshold=80,
        minLineLength=int(min(w, h) * 0.15),
        maxLineGap=15
    )
    
    if lines is None or len(lines) == 0:
        return 0.0
    
    angles = []
    lengths = []
    
    for line in lines:
        pts = line.ravel()
        if len(pts) < 4:
            continue
        x1, y1, x2, y2 = int(pts[0]), int(pts[1]), int(pts[2]), int(pts[3])
        dx = x2 - x1
        dy = y2 - y1
        length = np.sqrt(dx * dx + dy * dy)
        
        # Calculate raw angle in degrees
        angle_rad = np.arctan2(dy, dx)
        angle_deg = np.degrees(angle_rad)
        
        # Normalize angle to near-horizontal [-45, 45] or near-vertical [-45, 45]
        if -45 <= angle_deg <= 45:
            # Near horizontal
            if abs(angle_deg) <= max_angle_deg:
                angles.append(angle_deg)
                lengths.append(length)
        elif angle_deg > 45:
            # Near vertical (90 deg)
            dev = angle_deg - 90
            if abs(dev) <= max_angle_deg:
                angles.append(dev)
                lengths.append(length)
        elif angle_deg < -45:
            # Near vertical (-90 deg)
            dev = angle_deg + 90
            if abs(dev) <= max_angle_deg:
                angles.append(dev)
                lengths.append(length)
                
    if not angles:
        return 0.0
    
    # Weighted median angle based on line lengths
    angles = np.array(angles)
    lengths = np.array(lengths)
    
    median_angle = float(np.median(angles))
    close_mask = np.abs(angles - median_angle) < 5.0
    
    if np.sum(close_mask) > 0:
        skew_angle = float(np.average(angles[close_mask], weights=lengths[close_mask]))
    else:
        skew_angle = median_angle
        
    return skew_angle


def deskew_image(gray_image: np.ndarray, angle: float) -> np.ndarray:
    """
    Rotate image to correct skew, padding with clean white background.
    """
    if abs(angle) < 0.25:
        return gray_image
    
    h, w = gray_image.shape[:2]
    center = (w // 2, h // 2)
    
    rot_mat = cv2.getRotationMatrix2D(center, angle, 1.0)
    
    # Calculate new bounding dimensions to avoid clipping
    cos = np.abs(rot_mat[0, 0])
    sin = np.abs(rot_mat[0, 1])
    new_w = int((h * sin) + (w * cos))
    new_h = int((h * cos) + (w * sin))
    
    rot_mat[0, 2] += (new_w / 2) - center[0]
    rot_mat[1, 2] += (new_h / 2) - center[1]
    
    deskewed = cv2.warpAffine(
        gray_image,
        rot_mat,
        (new_w, new_h),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=255
    )
    return deskewed


def denoise_image(gray_image: np.ndarray) -> np.ndarray:
    """
    Apply bilateral filter to smooth noise/paper grain while keeping diagram edges sharp.
    """
    return cv2.bilateralFilter(gray_image, d=7, sigmaColor=45, sigmaSpace=45)


def apply_clahe(gray_image: np.ndarray, clip_limit: float = 2.0, grid_size: Tuple[int, int] = (8, 8)) -> np.ndarray:
    """
    Apply Contrast Limited Adaptive Histogram Equalization (CLAHE) for even contrast.
    """
    clahe = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=grid_size)
    return clahe.apply(gray_image)


def normalize_background(gray_image: np.ndarray) -> np.ndarray:
    """
    Normalize non-uniform illumination and shadows (common in smartphone photos of sketches).
    Uses morphological closing to estimate background surface and divides it out.
    """
    kernel_size = max(25, int(min(gray_image.shape[:2]) * 0.05))
    if kernel_size % 2 == 0:
        kernel_size += 1
    
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (kernel_size, kernel_size))
    background = cv2.morphologyEx(gray_image, cv2.MORPH_CLOSE, kernel)
    
    # Division normalization to flatten lighting variations
    normalized = cv2.divide(gray_image, background, scale=255)
    return normalized


def is_clean_digital_diagram(gray_image: np.ndarray) -> bool:
    """
    Detect whether an image is already a clean white-background digital diagram
    or crisp scan (vs. a camera photo with uneven lighting / ruled paper).
    """
    white_ratio = float(np.mean(gray_image >= 240))
    bg_pixels = gray_image[gray_image >= 200]
    bg_std = float(np.std(bg_pixels)) if bg_pixels.size > 0 else 99.0
    return white_ratio >= 0.65 and bg_std <= 9.0


def clean_image(
    image_input: Union[str, Path, bytes, np.ndarray],
    enable_deruling: bool = True,
    deruling_mode: str = "auto"
) -> np.ndarray:
    """
    Full preprocessing pipeline:
    1. Load image & convert to grayscale
    2. Deskew via Hough Line Transform rotation correction
    3. For clean digital/white-background diagrams, preserve sharp text & thin lines
       (skipping destructive blur, morphological division, and line-erasing deruling).
    4. For camera photos / ruled paper, run deruling + bilateral denoise + CLAHE + background normalization.
    
    Returns:
        np.ndarray: Cleaned, deskewed, high-contrast grayscale image.
    """
    # 1. Load image
    raw = load_image(image_input)
    
    # Convert to grayscale
    if len(raw.shape) == 3 and raw.shape[2] == 3:
        gray = cv2.cvtColor(raw, cv2.COLOR_BGR2GRAY)
    else:
        gray = raw.copy()
        
    # 2. Deskew using Hough Line Transform
    skew_angle = estimate_skew_angle(gray)
    deskewed = deskew_image(gray, skew_angle)

    # Fast-path for already-clean digital diagrams and crisp white-background scans
    if is_clean_digital_diagram(deskewed):
        return deskewed
        
    # 3. Deruling line removal
    effective_mode = "off" if not enable_deruling else deruling_mode
    deruled = remove_ruling(deskewed, enabled=enable_deruling, mode=effective_mode)
        
    # 4. Denoise
    denoised = denoise_image(deruled)
    
    # 5. CLAHE contrast normalization
    contrast_norm = apply_clahe(denoised, clip_limit=2.0)
    
    # 6. Normalize uneven illumination / shadow gradients
    cleaned = normalize_background(contrast_norm)
    
    return cleaned


def prepare_vlm_image(
    image_input: Union[str, Path, bytes, np.ndarray],
    max_dim: int = 1024
) -> np.ndarray:
    """
    Prepare a clean, minimally-processed image for VLM extraction:
    resized to at most `max_dim` on the longest side, with mild contrast
    enhancement only (preserving color and fine details like thin connectors).
    """
    raw = load_image(image_input)
    h, w = raw.shape[:2]
    longest = max(h, w)
    if longest > max_dim:
        scale = max_dim / float(longest)
        new_w = max(1, int(round(w * scale)))
        new_h = max(1, int(round(h * scale)))
        interp = cv2.INTER_AREA if scale < 1.0 else cv2.INTER_CUBIC
        resized = cv2.resize(raw, (new_w, new_h), interpolation=interp)
    else:
        resized = raw.copy()

    # Mild contrast enhancement (LAB L-channel CLAHE with low clipLimit)
    if len(resized.shape) == 3 and resized.shape[2] == 3:
        lab = cv2.cvtColor(resized, cv2.COLOR_BGR2LAB)
        l_chan, a_chan, b_chan = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=1.2, tileGridSize=(8, 8))
        l_enhanced = clahe.apply(l_chan)
        merged = cv2.merge((l_enhanced, a_chan, b_chan))
        return cv2.cvtColor(merged, cv2.COLOR_LAB2BGR)
    else:
        clahe = cv2.createCLAHE(clipLimit=1.2, tileGridSize=(8, 8))
        return clahe.apply(resized)
