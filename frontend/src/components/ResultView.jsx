import React, { useState } from 'react';

// Helper to convert SVG content or URL to a high-resolution PNG using HTML5 Canvas
function downloadSvgAsPng(svgContent, svgUrl, filename) {
  return new Promise((resolve, reject) => {
    const processMarkup = (markup) => {
      let cleaned = markup;
      if (!cleaned.includes('xmlns="http://www.w3.org/2000/svg"')) {
        cleaned = cleaned.replace('<svg', '<svg xmlns="http://www.w3.org/2000/svg"');
      }
      const svgBlob = new Blob([cleaned], { type: 'image/svg+xml;charset=utf-8' });
      const blobUrl = URL.createObjectURL(svgBlob);
      const img = new Image();

      img.onload = () => {
        try {
          // Render at 2x scale for crisp diagram lines and text
          const scale = 2;
          const width = (img.naturalWidth || 600) * scale;
          const height = (img.naturalHeight || 800) * scale;

          const canvas = document.createElement('canvas');
          canvas.width = width;
          canvas.height = height;
          const ctx = canvas.getContext('2d');

          // Clean opaque white background
          ctx.fillStyle = '#ffffff';
          ctx.fillRect(0, 0, width, height);
          ctx.drawImage(img, 0, 0, width, height);

          URL.revokeObjectURL(blobUrl);

          canvas.toBlob((pngBlob) => {
            if (!pngBlob) {
              reject(new Error('Canvas PNG generation failed'));
              return;
            }
            const pngUrl = URL.createObjectURL(pngBlob);
            const a = document.createElement('a');
            a.href = pngUrl;
            a.download = filename;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            URL.revokeObjectURL(pngUrl);
            resolve();
          }, 'image/png');
        } catch (err) {
          URL.revokeObjectURL(blobUrl);
          reject(err);
        }
      };

      img.onerror = (e) => {
        URL.revokeObjectURL(blobUrl);
        reject(e);
      };

      img.src = blobUrl;
    };

    if (svgContent) {
      processMarkup(svgContent);
    } else if (svgUrl) {
      fetch(svgUrl)
        .then((res) => {
          if (!res.ok) throw new Error(`HTTP ${res.status}`);
          return res.text();
        })
        .then(processMarkup)
        .catch(reject);
    } else {
      reject(new Error('No SVG source available'));
    }
  });
}

export function ResultView({ job, onReset }) {
  const [activeTab, setActiveTab] = useState('svg'); // 'svg' | 'tex'
  const [showCleaned, setShowCleaned] = useState(true);
  const [copied, setCopied] = useState(false);
  const [downloading, setDownloading] = useState(null); // 'png' | 'svg' | 'tex' | 'pdf' | 'image' | null

  if (!job) return null;

  const handleCopyCode = () => {
    if (job.tex_content) {
      navigator.clipboard.writeText(job.tex_content);
      setCopied(true);
      setTimeout(() => setCopied(false), 2200);
    }
  };

  const handleDownload = async (fileType, filename) => {
    if (downloading) return;
    setDownloading(fileType);

    const safeFilename = filename || `diagram_${(job.job_id || 'result').slice(0, 8)}.${fileType}`;

    try {
      // 1. Try dedicated backend download endpoint
      try {
        const response = await fetch(`/jobs/${job.job_id}/download/${fileType}`);
        if (response.ok) {
          const blob = await response.blob();
          const blobUrl = URL.createObjectURL(blob);
          const a = document.createElement('a');
          a.href = blobUrl;
          a.download = safeFilename;
          document.body.appendChild(a);
          a.click();
          document.body.removeChild(a);
          URL.revokeObjectURL(blobUrl);
          setDownloading(null);
          return;
        }
      } catch (endpointErr) {
        console.warn(`Dedicated download failed for ${fileType}, running fallback:`, endpointErr);
      }

      // 2. Client-side fallback for PNG (Canvas rasterization)
      if (fileType === 'png') {
        await downloadSvgAsPng(job.svg_content, job.svg_url, safeFilename);
        setDownloading(null);
        return;
      }

      // 3. Fallback for SVG from in-memory content
      if (fileType === 'svg' && job.svg_content) {
        const blob = new Blob([job.svg_content], { type: 'image/svg+xml;charset=utf-8' });
        const blobUrl = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = blobUrl;
        a.download = safeFilename;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(blobUrl);
        setDownloading(null);
        return;
      }

      // 4. Fallback for TeX from in-memory source
      if (fileType === 'tex' && job.tex_content) {
        const blob = new Blob([job.tex_content], { type: 'text/plain;charset=utf-8' });
        const blobUrl = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = blobUrl;
        a.download = safeFilename;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(blobUrl);
        setDownloading(null);
        return;
      }

      // 5. Direct static file URL fetch fallback
      const urlMap = {
        svg: job.svg_url,
        png: job.png_url,
        tex: job.tex_url,
        pdf: job.pdf_url,
        cleaned: job.cleaned_url,
        original: job.original_url,
      };
      const directUrl = urlMap[fileType];
      if (directUrl) {
        const res = await fetch(directUrl);
        if (res.ok) {
          const blob = await res.blob();
          const blobUrl = URL.createObjectURL(blob);
          const a = document.createElement('a');
          a.href = blobUrl;
          a.download = safeFilename;
          document.body.appendChild(a);
          a.click();
          document.body.removeChild(a);
          URL.revokeObjectURL(blobUrl);
          setDownloading(null);
          return;
        }
      }

      throw new Error(`Unable to download ${fileType} artifact`);
    } catch (err) {
      console.error(`Download failed for ${fileType}:`, err);
      alert(`Could not download .${fileType} file: ${err.message}`);
    } finally {
      setDownloading(null);
    }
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
            onClick={() => handleDownload('tex', `${job.job_id}.tex`)}
            disabled={!job.tex_url && !job.tex_content}
            title="Download TikZ LaTeX source (.tex)"
          >
            {downloading === 'tex' ? '⏳ .tex' : '⬇ .tex'}
          </button>

          <button
            className="btn btn-outline"
            onClick={() => handleDownload('pdf', `${job.job_id}.pdf`)}
            disabled={!job.pdf_url}
            title="Download Standalone PDF (.pdf)"
          >
            {downloading === 'pdf' ? '⏳ .pdf' : '⬇ .pdf'}
          </button>

          <button
            className="btn btn-outline"
            onClick={() => handleDownload('png', `${job.job_id}.png`)}
            disabled={!job.png_url && !job.svg_content && !job.svg_url}
            title="Download High-Resolution Image (.png)"
          >
            {downloading === 'png' ? '⏳ .png' : '⬇ .png'}
          </button>

          <button
            className="btn btn-primary"
            onClick={() => handleDownload('svg', `${job.job_id}.svg`)}
            disabled={!job.svg_url && !job.svg_content}
            title="Download Scalable Vector Graphic (.svg)"
          >
            {downloading === 'svg' ? '⏳ .svg' : '⬇ .svg'}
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
            <div className="card-actions">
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
              <button
                className="btn-icon-download"
                onClick={() =>
                  handleDownload(
                    showCleaned && job.cleaned_url ? 'cleaned' : 'original',
                    showCleaned ? `sketch_cleaned_${job.job_id}.png` : `sketch_raw_${job.job_id}.png`
                  )
                }
                title="Download sketch image"
              >
                ⬇ Image
              </button>
            </div>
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
