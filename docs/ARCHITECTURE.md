# Architecture Deep-Dive

Sketch2TikZ separates **perceptual extraction** (handled by a vision-language model) from **code generation** (handled by deterministic Python synthesizers and validated Pydantic schemas).

## 1. Design Rationale: Constrained JSON vs. Direct LaTeX Generation

Generating raw TikZ/LaTeX directly from a vision model frequently produces unbalanced braces, undefined macros, overlapping coordinates, or invalid `\write18` constructs. Instead, Sketch2TikZ enforces a strict boundary:

1. **VLM outputs schema-validated JSON only**: Either `DiagramStructure` (`nodes`, `edges`, `diagram_type`) or `PlotSpec` (`x_range`, `y_range`, `curves`, `marked_points`, `axis_lines`).
2. **Deterministic synthesizers emit LaTeX**:
   - `build_dynamic_tikz_from_structure` and `build_multi_column_flowchart_tikz` for flowcharts (`backend/app/services/template_editor.py`).
   - `build_block_diagram_tikz` for 2D block diagrams with orthogonal routing and `0.1cm` grid snapping.
   - `plot_generator.py` for `pgfplots` function plots.
3. **Bounded repair loops**:
   - Extraction retries up to `max_retries=3` on Pydantic validation errors, feeding the exact validation error back to the model.
   - Compilation retries up to `max_attempts=3` (`compile_and_self_correct` in `backend/app/services/compile_tex.py`), passing the `pdflatex`/`latexmk` error log to `edit_planner.py`.

## 2. Split-Image Preprocessing Pipeline

Implemented in `backend/app/processing/preprocess.py` and `backend/app/processing/deruling.py`:

- **`vlm_input.png`** (`prepare_vlm_image`): Resized to `max_dim=1024` on the longest edge with mild LAB L-channel contrast (`clipLimit=1.2`). Preserves color and thin grey connectors that aggressive binarization would erase.
- **`cleaned.png`** (`clean_image`): Grayscale + Hough-transform deskew + optional ruling-line removal (`auto` / `on` / `off`) + bilateral denoise + CLAHE (`clipLimit=2.0`) + morphological background normalization.
  - **Auto Deruling (`detect_ruled_lines_auto`)**: Clusters horizontal Hough segments by row, merges collinear intervals, and triggers Telea inpainting only when `>= 5` rows each span `> 70%` of image width with normalized spacing `CV < 0.15`. Dark ink pixels (`gray <= ink_thresh` or high saturation) are masked out before inpainting.

## 3. Dense-Diagram Mode (11–24 CV Boxes)

For complex system architectures (`> 10` and `<= 24` boxes), single-pass JSON extraction can hit Groq's 1,000-OTPM output cap. `vlm_extract.py` routes these through a 3-step CV-assisted pipeline:

1. **Contour Detection (`detect_dense_diagram_boxes`)**: Combines Canny edges, adaptive thresholding, and light-border binary thresholding; rejects boxes `> 25%` of image area, low-rectangularity line-merged contours (`extent < 0.72`), and bottom-left legend regions.
2. **Numbered Tagging & Labeling**: Renders `debug_boxes.png` and `numbered_boxes.png` (`[1]..[N]`), then labels boxes with VLM-crop fallback.
3. **Edges-Only Extraction & Validation**: Extracts compact `[from, to, dir, label]` tuples (`max_tokens=980`, `allow_step_down=False`), fails loudly on `finish_reason == "length"`, and raises `"diagram too complex"` if fewer than half the expected `N - 1` connections are found. Progress is checkpointed to `dense_checkpoint.json`.

## 4. Sandboxed Recompilation

Implemented in `backend/app/services/recompile_service.py`:

- Maximum source size: `50 KB`.
- Blocked commands: `\input`, `\include`, `\openin`, `\openout`, `\write18`, `\immediate\write`.
- Executed in an isolated temporary directory with `-no-shell-escape`, `-openin_any=p`, `-openout_any=p`, and a `15s` subprocess timeout.
