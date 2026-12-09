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


def detect_ruled_lines_auto(gray: np.ndarray) -> tuple[bool, list]:
    """
    Auto-detect notebook ruling lines:
    Requires >= 5 near-horizontal rows, each spanning > 70% of image width
    (merging collinear segments on the same row), with near-uniform spacing
    (coefficient of variation < 0.15).
    """
    h, w = gray.shape[:2]
    detected_lines = find_horizontal_ruling_lines(gray)
    if not detected_lines or w <= 0:
        return False, []

    # Cluster all near-horizontal segments into rows by mid_y
    sorted_lines = sorted(detected_lines, key=lambda l: (l[1] + l[3]) / 2.0)
    groups: list[list] = [[sorted_lines[0]]]
    for line in sorted_lines[1:]:
        mid_y = (line[1] + line[3]) / 2.0
        prev_y = (groups[-1][-1][1] + groups[-1][-1][3]) / 2.0
        if abs(mid_y - prev_y) < 10:
            groups[-1].append(line)
        else:
            groups.append([line])

    # Keep rows whose merged horizontal span exceeds 70% of image width
    full_rows: list[tuple[float, list]] = []
    for grp in groups:
        intervals = sorted((min(l[0], l[2]), max(l[0], l[2])) for l in grp)
        merged_w = 0.0
        cur_s, cur_e = intervals[0]
        for s, e in intervals[1:]:
            if s <= cur_e + 12:
                cur_e = max(cur_e, e)
            else:
                merged_w += cur_e - cur_s
                cur_s, cur_e = s, e
        merged_w += cur_e - cur_s
        if merged_w > 0.70 * w:
            row_y = float(np.mean([(l[1] + l[3]) / 2.0 for l in grp]))
            full_rows.append((row_y, grp))

    if len(full_rows) < 5:
        return False, []

    row_ys = [r[0] for r in full_rows]
    spacings = np.diff(row_ys)
    # Estimate fundamental line spacing (handles occasional occluded rows at 2x/3x spacing)
    base_spacing = float(np.percentile(spacings, 25))
    if base_spacing <= 1e-5:
        return False, []

    # Map each spacing to its per-line equivalent (dividing by nearest integer multiple 1, 2, 3...)
    unit_spacings = []
    for sp in spacings:
        mult = max(1, int(round(sp / base_spacing)))
        unit_spacings.append(sp / mult)

    mean_unit = float(np.mean(unit_spacings))
    if mean_unit <= 1e-5:
        return False, []

    cv = float(np.std(unit_spacings) / mean_unit)
    if cv < 0.15:
        ruling_lines = [l for _, grp in full_rows for l in grp]
        return True, ruling_lines

    return False, []


def remove_ruling(
    image: np.ndarray,
    enabled: bool = True,
    mode: str = "auto"
) -> np.ndarray:
    """
    Detect long, evenly-spaced, near-horizontal ruling lines in notebook paper
    and inpaint them out, while protecting dark ink pixels.

    Args:
        image: np.ndarray (Grayscale or BGR)
        enabled: legacy bool flag (if False, forces mode='off')
        mode: 'auto' | 'on' | 'off'

    Returns:
        np.ndarray: Cleaned image with notebook ruling lines inpainted
    """
    effective_mode = "off" if (not enabled or mode == "off") else mode
    if effective_mode == "off":
        return image

    is_color = len(image.shape) == 3 and image.shape[2] == 3
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if is_color else image.copy()
    h, w = gray.shape[:2]

    if effective_mode == "auto":
        should_remove, ruling_lines = detect_ruled_lines_auto(gray)
        if not should_remove or not ruling_lines:
            return image
    else:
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

    # Protect dark ink: only inpaint pixels that are lighter or more coloured than the ink threshold
    otsu_thresh, _ = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    ink_thresh = min(130.0, float(otsu_thresh) * 0.75)
    lighter_than_ink = gray > ink_thresh
    if is_color:
        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
        more_coloured = hsv[:, :, 1] > 35
        safe_to_inpaint = np.logical_or(lighter_than_ink, more_coloured)
    else:
        safe_to_inpaint = lighter_than_ink

    protected_mask = np.where(np.logical_and(dilated_mask > 0, safe_to_inpaint), np.uint8(255), np.uint8(0))
    if not np.any(protected_mask):
        return image

    # Inpaint the masked ruling lines
    if is_color:
        inpainted = cv2.inpaint(image, protected_mask, inpaintRadius=3, flags=cv2.INPAINT_TELEA)
    else:
        inpainted = cv2.inpaint(gray, protected_mask, inpaintRadius=3, flags=cv2.INPAINT_TELEA)

    return inpainted
