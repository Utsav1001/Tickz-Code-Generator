import React, { useState } from 'react';

export function ResultView({ job, onReset }) {
  const [activeTab, setActiveTab] = useState('svg'); // 'svg' | 'tex' | 'struct'
  const [showCleaned, setShowCleaned] = useState(true);
  const [copied, setCopied] = useState(false);

  if (!job) return null;

  const handleCopyCode = () => {
    if (job.tex_content) {
      navigator.clipboard.writeText(job.tex_content);
      setCopied(true);
      setTimeout(() => setCopied(false), 2200);
    }
  };

  const handleDownload = (url, filename) => {
    if (!url) return;
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
  };

  const isSuccess = job.status === 'done';
  const isReview = job.status === 'needs_manual_review';

  return (
    <div className="result-container">
      {/* Header Bar */}
      <header className="result-header">
        <div className="header-info">
          <div className="title-row">
            <h2 className="file-title">{job.filename || 'Hand-Drawn Sketch'}</h2>
            <span className={`status-badge ${job.status}`}>
              {isSuccess ? 'Compiled Standalone' : isReview ? 'Needs Manual Review' : 'Processing'}
            </span>
          </div>
          <p className="subtitle">
            Matched Template: <strong>{job.matched_template}</strong> &bull; Similarity:{' '}
            <strong>{(job.similarity_score * 100).toFixed(1)}%</strong> &bull; Job ID: <code>{job.job_id}</code>
          </p>
        </div>

        <div className="header-actions">
          <button
            className="btn btn-secondary"
            onClick={handleCopyCode}
            title="Copy LaTeX TikZ code to clipboard"
          >
            {copied ? '✓ Copied!' : '📋 Copy TikZ'}
          </button>

          <button
            className="btn btn-outline"
            onClick={() => handleDownload(job.tex_url, `${job.job_id}.tex`)}
            disabled={!job.tex_url}
          >
            ⬇ .tex
          </button>

          <button
            className="btn btn-outline"
            onClick={() => handleDownload(job.pdf_url, `${job.job_id}.pdf`)}
            disabled={!job.pdf_url}
          >
            ⬇ .pdf
          </button>

          <button
            className="btn btn-primary"
            onClick={() => handleDownload(job.svg_url, `${job.job_id}.svg`)}
            disabled={!job.svg_url}
          >
            ⬇ .svg
          </button>

          <button className="btn btn-new" onClick={onReset}>
            + New Sketch
          </button>
        </div>
      </header>

      {/* Review Warning if any */}
      {isReview && (
        <div className="alert-warning">
          <div className="alert-title">⚠️ LaTeX Compilation Note</div>
          <p>The diagram could not complete standalone compilation after 3 attempts. Review the error log below.</p>
          {job.error_log && <pre className="error-log-box">{job.error_log}</pre>}
        </div>
      )}

      {/* Side-by-Side Comparison Area */}
      <div className="comparison-grid">
        {/* Left: Original / Cleaned Sketch */}
        <div className="card sketch-card">
          <div className="card-header">
            <div className="card-title-group">
              <span className="card-icon">📷</span>
              <span className="card-title">Hand-Drawn Sketch</span>
            </div>
            {job.cleaned_url && (
              <div className="pill-toggle">
                <button
                  className={`toggle-btn ${!showCleaned ? 'active' : ''}`}
                  onClick={() => setShowCleaned(false)}
                >
                  Raw Photo
                </button>
                <button
                  className={`toggle-btn ${showCleaned ? 'active' : ''}`}
                  onClick={() => setShowCleaned(true)}
                >
                  Deskewed & Deruled
                </button>
              </div>
            )}
          </div>

          <div className="img-container">
            <img
              src={showCleaned && job.cleaned_url ? job.cleaned_url : job.original_url}
              alt="Hand-drawn diagram sketch"
              className="preview-img"
            />
          </div>
        </div>

        {/* Right: Rendered OpenTikZ Vector / Code Area */}
        <div className="card output-card">
          <div className="card-header">
            <div className="card-title-group">
              <span className="card-icon">🎨</span>
              <span className="card-title">Compiled OpenTikZ Output</span>
            </div>

            <div className="view-mode-tabs">
              <button
                className={`tab-btn ${activeTab === 'svg' ? 'active' : ''}`}
                onClick={() => setActiveTab('svg')}
              >
                Vector SVG
              </button>
              <button
                className={`tab-btn ${activeTab === 'tex' ? 'active' : ''}`}
                onClick={() => setActiveTab('tex')}
              >
                TikZ Code
              </button>
            </div>
          </div>

          <div className="output-content">
            {activeTab === 'svg' ? (
              <div className="svg-wrapper">
                {job.svg_content ? (
                  <div
                    className="rendered-svg-target"
                    dangerouslySetInnerHTML={{ __html: job.svg_content }}
                  />
                ) : job.svg_url ? (
                  <img src={job.svg_url} alt="Rendered OpenTikZ SVG" className="rendered-svg-img" />
                ) : (
                  <div className="empty-placeholder">SVG preview generating...</div>
                )}
              </div>
            ) : (
              <div className="code-viewer-wrapper">
                <pre className="code-block">
                  <code>{job.tex_content || 'No TikZ source available.'}</code>
                </pre>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

export default ResultView;
