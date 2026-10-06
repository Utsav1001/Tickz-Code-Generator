import React, { useState, useRef } from 'react';
import { usePollJob } from './hooks/usePollJob';
import { ResultView } from './components/ResultView';
import './App.css';

export function App() {
  const [activeJobId, setActiveJobId] = useState(null);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadError, setUploadError] = useState(null);
  const [derulingEnabled, setDerulingEnabled] = useState(true);
  const [dragOver, setDragOver] = useState(false);

  const fileInputRef = useRef(null);

  // Hook for 2s polling
  const { job, loading: isPolling, isDone, isReview } = usePollJob(activeJobId, !!activeJobId);

  const handleFileUpload = async (file) => {
    if (!file) return;
    setIsUploading(true);
    setUploadError(null);

    const formData = new FormData();
    formData.append('file', file);

    try {
      // 1. Upload & Preprocess & Extract Structure
      const uploadRes = await fetch(`/upload?deruling=${derulingEnabled}&extract=true`, {
        method: 'POST',
        body: formData,
      });

      if (!uploadRes.ok) {
        const errData = await uploadRes.json().catch(() => ({}));
        throw new Error(errData.detail || `Upload failed (HTTP ${uploadRes.status})`);
      }

      const uploadData = await uploadRes.json();
      const jobId = uploadData.job_id;
      setActiveJobId(jobId);

      // 2. Trigger Template Matching
      await fetch(`/jobs/${jobId}/match`);

      // 3. Trigger TikZ Generation
      await fetch(`/jobs/${jobId}/generate`);

      // 4. Trigger LaTeX Compilation
      await fetch(`/jobs/${jobId}/compile`, { method: 'POST' });

    } catch (err) {
      setUploadError(err.message);
    } finally {
      setIsUploading(false);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setDragOver(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFileUpload(e.dataTransfer.files[0]);
    }
  };

  const handleSelectSample = async (sampleNum, type) => {
    try {
      setIsUploading(true);
      setUploadError(null);
      // Fetch sample from tests/samples or storage
      const filename = `${type}_sample_${sampleNum}.png`;
      const res = await fetch(`/storage/${filename}`);
      if (!res.ok) {
        // Create sample via synthetic fallback endpoint or upload
        const blob = await fetch(`/storage/${filename}`).then(r => r.blob()).catch(() => null);
        if (blob) {
          handleFileUpload(new File([blob], filename, { type: 'image/png' }));
          return;
        }
      }
    } catch (e) {
      // If direct fetch fails, use standard file input
    } finally {
      setIsUploading(false);
    }
  };

  const handleReset = () => {
    setActiveJobId(null);
    setUploadError(null);
  };

  return (
    <div className="app-root">
      {/* Navbar */}
      <nav className="navbar">
        <div className="nav-brand">
          <span className="brand-logo">📐</span>
          <span className="brand-name">Sketch2TikZ</span>
          <span className="brand-badge">v1.0 &bull; OpenTikZ Verified</span>
        </div>
        <div className="nav-links">
          <a
            href="https://github.com/opentikz/opentikz"
            target="_blank"
            rel="noreferrer"
            className="nav-link"
          >
            OpenTikZ Library ↗
          </a>
        </div>
      </nav>

      {/* Main Content Area */}
      <main className="main-content">
        {!activeJobId ? (
          <div className="upload-view">
            <div className="hero-section">
              <h1 className="hero-title">
                Hand-Drawn Sketches into <span className="gradient-text">Verified TikZ Code</span>
              </h1>
              <p className="hero-description">
                Convert phone photos of flowchart sketches and block diagrams into publication-grade,
                compilable LaTeX TikZ figures using pre-verified parametric OpenTikZ templates.
              </p>
            </div>

            {/* Drag & Drop Upload Zone */}
            <div
              className={`dropzone ${dragOver ? 'drag-over' : ''} ${isUploading ? 'uploading' : ''}`}
              onDragOver={(e) => {
                e.preventDefault();
                setDragOver(true);
              }}
              onDragLeave={() => setDragOver(false)}
              onDrop={handleDrop}
              onClick={() => fileInputRef.current?.click()}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept="image/*"
                className="hidden-file-input"
                onChange={(e) => {
                  if (e.target.files && e.target.files[0]) {
                    handleFileUpload(e.target.files[0]);
                  }
                }}
              />

              <div className="dropzone-icon">{isUploading ? '⏳' : '📤'}</div>
              <h3 className="dropzone-heading">
                {isUploading ? 'Uploading & Processing...' : 'Drop your hand-drawn diagram photo here'}
              </h3>
              <p className="dropzone-sub">or click to browse files (PNG, JPG, WebP)</p>

              {/* Deruling Toggle Switch */}
              <div
                className="deruling-toggle-wrapper"
                onClick={(e) => e.stopPropagation()}
              >
                <label className="switch-label">
                  <input
                    type="checkbox"
                    checked={derulingEnabled}
                    onChange={(e) => setDerulingEnabled(e.target.checked)}
                  />
                  <span className="slider round"></span>
                </label>
                <span className="toggle-text">
                  Auto-Remove Notebook Ruling Lines & Inpaint
                </span>
              </div>
            </div>

            {uploadError && (
              <div className="upload-error-box">
                <span className="error-icon">⚠️</span>
                <span>{uploadError}</span>
              </div>
            )}

            {/* Feature Badges */}
            <div className="features-grid">
              <div className="feature-card">
                <div className="feature-icon">🧹</div>
                <h4 className="feature-title">Computer Vision Preprocessing</h4>
                <p className="feature-desc">Hough deskew rotation, bilateral denoising, CLAHE contrast leveling & line inpainting.</p>
              </div>
              <div className="feature-card">
                <div className="feature-icon">🎯</div>
                <h4 className="feature-title">Template Matching (pgvector)</h4>
                <p className="feature-desc">Dense MiniLM-L6 vector embeddings match your sketch against verified OpenTikZ templates.</p>
              </div>
              <div className="feature-card">
                <div className="feature-icon">⚡</div>
                <h4 className="feature-title">3-Attempt Self-Correction</h4>
                <p className="feature-desc">Subprocess compilation catches syntax errors and auto-corrects them with guaranteed compilation.</p>
              </div>
            </div>
          </div>
        ) : (
          /* Processing State or Result View */
          <div className="active-job-view">
            {!isDone && !isReview && (
              <div className="processing-card">
                <div className="processing-spinner"></div>
                <h3 className="processing-title">Transforming Diagram into TikZ...</h3>
                <p className="processing-subtitle">
                  Running preprocessing &bull; VLM structure extraction &bull; pgvector matching &bull; TeX Live compilation
                </p>
                <div className="progress-bar-container">
                  <div className="progress-bar-fill"></div>
                </div>
              </div>
            )}

            {job && (isDone || isReview) && (
              <ResultView job={job} onReset={handleReset} />
            )}
          </div>
        )}
      </main>

      {/* Footer */}
      <footer className="app-footer">
        <p>Sketch2TikZ &bull; Vendored OpenTikZ templates under CC0-1.0 & MIT licenses.</p>
      </footer>
    </div>
  );
}

export default App;
