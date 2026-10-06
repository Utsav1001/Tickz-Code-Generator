import cv2
import numpy as np
from typing import List, Tuple, Optional


def find_horizontal_ruling_lines(
    gray_image: np.ndarray,
    min_line_len_ratio: float = 0.25,
    max_angle_deg: float = 3.5,
    gap_threshold: int = 30
) -> List[Tuple[int, int, int, int]]:
    """
    Detect long horizontal ruling lines in a notebook page image using Hough transform
    and morphological filtering.
    """
    h, w = gray_image.shape[:2]
    
    # 1. Morphological horizontal feature enhancement
    binary = cv2.adaptiveThreshold(
        gray_image,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY_INV,
        21,
        10
    )
    
    # Isolate horizontal segments with a horizontal structuring element
    h_kernel_len = max(15, int(w * 0.04))
    h_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (h_kernel_len, 1))
    horizontal = cv2.morphologyEx(binary, cv2.MORPH_OPEN, h_kernel)
    
    # 2. Probabilistic Hough Transform
    min_line_length = int(w * min_line_len_ratio)
    max_line_gap = gap_threshold
    
    lines = cv2.HoughLinesP(
        horizontal,
        rho=1,
        theta=np.pi / 180,
        threshold=40,
        minLineLength=min_line_length,
        maxLineGap=max_line_gap
    )
    
    if lines is None:
        return []
    
    horizontal_lines = []
    for line in lines:
        pts = line.ravel()
        if len(pts) < 4:
            continue
        x1, y1, x2, y2 = int(pts[0]), int(pts[1]), int(pts[2]), int(pts[3])
        dx = x2 - x1
        dy = y2 - y1
        if dx == 0:
            continue
        angle = np.degrees(np.arctan2(abs(dy), abs(dx)))
        if angle <= max_angle_deg or angle >= (180 - max_angle_deg):
            horizontal_lines.append((x1, y1, x2, y2))
            
    return horizontal_lines


def filter_periodic_ruling_lines(
    lines: List[Tuple[int, int, int, int]],
    image_shape: Tuple[int, int]
) -> List[Tuple[int, int, int, int]]:
    """
    Group lines by their Y position to identify repeating/regularly spaced notebook ruling lines.
    Preserves isolated diagram box edges while capturing repeating ruling lines.
    """
    if not lines:
        return []
    
    h, w = image_shape[:2]
    
    # Calculate mid Y for each line
    line_data = []
    for (x1, y1, x2, y2) in lines:
        mid_y = (y1 + y2) / 2.0
        span = abs(x2 - x1)
        line_data.append((mid_y, span, (int(x1), int(y1), int(x2), int(y2))))
        
    line_data.sort(key=lambda item: item[0])
    
    # Cluster lines that are on the same horizontal track (within 5 pixels)
    clustered_y = []
    current_cluster = [line_data[0]]
    
    for item in line_data[1:]:
        if abs(item[0] - current_cluster[-1][0]) <= 5:
            current_cluster.append(item)
        else:
            avg_y = sum(x[0] for x in current_cluster) / len(current_cluster)
            total_span = sum(x[1] for x in current_cluster)
            clustered_y.append((avg_y, total_span, [x[2] for x in current_cluster]))
            current_cluster = [item]
            
    if current_cluster:
        avg_y = sum(x[0] for x in current_cluster) / len(current_cluster)
        total_span = sum(x[1] for x in current_cluster)
        clustered_y.append((avg_y, total_span, [x[2] for x in current_cluster]))
        
    # If there are multiple tracks, check for spacing regularity or wide page coverage
    selected_lines = []
    for avg_y, total_span, cluster_lines in clustered_y:
        # If line covers significant page width (> 35%), it's a ruling line
        if total_span >= (w * 0.35):
            selected_lines.extend(cluster_lines)
        # Or if we have 3+ clusters and spacing is roughly consistent
        elif len(clustered_y) >= 3 and total_span >= (w * 0.20):
            selected_lines.extend(cluster_lines)
            
    return selected_lines if selected_lines else [l for l in lines if abs(l[2] - l[0]) > w * 0.4]


def remove_ruling(image: np.ndarray, enabled: bool = True) -> np.ndarray:
    """
    Detect long, evenly-spaced, near-horizontal ruling lines in notebook paper
    and inpaint them out.
    
    Args:
        image: np.ndarray (Grayscale or BGR)
        enabled: bool flag to enable/disable ruling line removal
        
    Returns:
        np.ndarray: Cleaned image with notebook ruling lines inpainted
    """
    if not enabled:
        return image
    
    is_color = len(image.shape) == 3 and image.shape[2] == 3
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if is_color else image.copy()
    h, w = gray.shape[:2]
    
    # Detect candidate horizontal ruling lines
    detected_lines = find_horizontal_ruling_lines(gray)
    ruling_lines = filter_periodic_ruling_lines(detected_lines, (h, w))
    
    if not ruling_lines:
        return image
    
    # Create line inpaint mask
    mask = np.zeros((h, w), dtype=np.uint8)
    for line in ruling_lines:
        pts = np.array(line).ravel()
        if len(pts) >= 4:
            cv2.line(mask, (int(pts[0]), int(pts[1])), (int(pts[2]), int(pts[3])), 255, thickness=2)
        
    # Dilate mask slightly to cover line thickness and anti-aliasing
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
    dilated_mask = cv2.dilate(mask, kernel, iterations=1)
    
    # Inpaint the masked ruling lines
    if is_color:
        inpainted = cv2.inpaint(image, dilated_mask, inpaintRadius=3, flags=cv2.INPAINT_TELEA)
    else:
        inpainted = cv2.inpaint(gray, dilated_mask, inpaintRadius=3, flags=cv2.INPAINT_TELEA)
        
    return inpainted
