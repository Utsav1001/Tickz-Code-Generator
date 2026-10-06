import React, { useState } from 'react';
import { BlurFade } from '@/components/ui/blur-fade';
import { Check, Copy, Download, Code, FileText, Image as ImageIcon, Camera, Layers, Info } from 'lucide-react';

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
    <BlurFade duration={0.35} blur="6px">
      <div className="result-container flex flex-col gap-5">
        {/* Header Bar */}
        <header className="result-header">
          <div className="header-info">
            <div className="title-row">
              <h2 className="file-title">{job.filename || 'Hand-Drawn Sketch'}</h2>
              <span className={`status-badge ${isSuccess ? 'done' : isReview ? 'needs_manual_review' : 'processing'}`}>
                {isSuccess ? '✓ Compiled Standalone' : isReview ? '⚠️ Needs Manual Review' : 'Processing'}
              </span>
            </div>
            
            {/* Explanatory subtitle explaining match score */}
            <p className="subtitle flex items-center flex-wrap gap-x-2 gap-y-1">
              <span>Template: <strong className="text-slate-800 dark:text-slate-200">{job.matched_template}</strong></span>
              <span>&bull;</span>
              <span className="flex items-center gap-1">
                Match Score: <strong className="text-slate-800 dark:text-slate-200">{(job.similarity_score * 100).toFixed(1)}%</strong>
                <span className="inline-flex items-center text-[10.5px] text-slate-500 font-mono" title="Cosine similarity between extracted graph structure and indexed OpenTikZ template vector space">
                  <Info className="w-3 h-3 text-slate-400 mr-0.5" />
                  (cosine similarity to OpenTikZ template)
                </span>
              </span>
              <span>&bull;</span>
              <span>Job ID: <code className="font-mono text-slate-500">{job.job_id}</code></span>
            </p>
          </div>

          <div className="header-actions">
            <button
              className="btn btn-secondary active:scale-95"
              onClick={handleCopyCode}
              title="Copy LaTeX TikZ code to clipboard"
            >
              {copied ? (
                <>
                  <Check className="w-3.5 h-3.5 text-emerald-500" />
                  <span className="text-emerald-500 font-medium">Copied!</span>
                </>
              ) : (
                <>
                  <Copy className="w-3.5 h-3.5" />
                  <span>Copy TikZ</span>
                </>
              )}
            </button>

            <button
              className="btn btn-outline active:scale-95"
              onClick={() => handleDownload('tex', `${job.job_id}.tex`)}
              disabled={!job.tex_url && !job.tex_content}
              title="Download TikZ LaTeX source (.tex)"
            >
              <Code className="w-3.5 h-3.5" />
              <span>{downloading === 'tex' ? '...' : '.tex'}</span>
            </button>

            <button
              className="btn btn-outline active:scale-95"
              onClick={() => handleDownload('pdf', `${job.job_id}.pdf`)}
              disabled={!job.pdf_url}
              title="Download Standalone PDF (.pdf)"
            >
              <FileText className="w-3.5 h-3.5" />
              <span>{downloading === 'pdf' ? '...' : '.pdf'}</span>
            </button>

            <button
              className="btn btn-outline active:scale-95"
              onClick={() => handleDownload('png', `${job.job_id}.png`)}
              disabled={!job.png_url && !job.svg_content && !job.svg_url}
              title="Download High-Resolution Image (.png)"
            >
              <ImageIcon className="w-3.5 h-3.5" />
              <span>{downloading === 'png' ? '...' : '.png'}</span>
            </button>

            <button
              className="btn btn-primary active:scale-95"
              onClick={() => handleDownload('svg', `${job.job_id}.svg`)}
              disabled={!job.svg_url && !job.svg_content}
              title="Download Scalable Vector Graphic (.svg)"
            >
              <Download className="w-3.5 h-3.5" />
              <span>{downloading === 'svg' ? 'Downloading...' : '⬇ .svg'}</span>
            </button>

            <button
              className="btn btn-new active:scale-95"
              onClick={onReset}
            >
              + New Sketch
            </button>
          </div>
        </header>

        {/* Review Warning if any */}
        {isReview && (
          <div className="p-4 rounded-xl border border-amber-300 dark:border-amber-500/40 bg-amber-50 dark:bg-amber-950/30 text-amber-800 dark:text-amber-200">
            <div className="font-semibold text-xs mb-1 flex items-center gap-2">
              <span>⚠️</span>
              <span>LaTeX Standalone Compilation Note</span>
            </div>
            <p className="text-xs text-amber-700 dark:text-amber-300/80 mb-2">
              The diagram topology was validated, but standalone TeX compilation encountered issues after 3 attempts.
            </p>
            {job.error_log && (
              <pre className="p-3 rounded-lg bg-slate-900 border border-slate-800 text-[11px] font-mono overflow-x-auto text-amber-200">
                {job.error_log}
              </pre>
            )}
          </div>
        )}

        {/* Side-by-Side Comparison Area */}
        <div className="comparison-grid">
          {/* Left: Original / Cleaned Sketch Card */}
          <div className="card sketch-card flex flex-col">
            <div className="card-header">
              <div className="card-title-group">
                <Camera className="w-4 h-4 text-sky-500" />
                <span className="card-title">Hand-Drawn Sketch</span>
              </div>
              <div className="card-actions flex items-center gap-2">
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
                  className="px-2.5 py-1 rounded-md bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 text-[11px] font-medium border border-slate-200 dark:border-slate-700 transition-colors"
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

            <div className="img-container flex-1">
              <img
                src={showCleaned && job.cleaned_url ? job.cleaned_url : job.original_url}
                alt="Hand-drawn diagram sketch"
                className="preview-img"
              />
            </div>
          </div>

          {/* Right: Rendered OpenTikZ Vector / Code Card */}
          <div className="card output-card flex flex-col">
            <div className="card-header">
              <div className="card-title-group">
                <Layers className="w-4 h-4 text-indigo-500" />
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

            <div className="output-content flex-1">
              {activeTab === 'svg' ? (
                <div className="svg-wrapper">
                  {job.svg_content ? (
                    <div
                      className="rendered-svg-target"
                      dangerouslySetInnerHTML={{ __html: job.svg_content }}
                    />
                  ) : job.svg_url ? (
                    <img src={job.svg_url} alt="Rendered OpenTikZ SVG" className="preview-img" />
                  ) : (
                    <div className="text-slate-400 text-xs">
                      Generating vector SVG preview...
                    </div>
                  )}
                </div>
              ) : (
                <div className="code-viewer-wrapper">
                  <pre className="whitespace-pre">
                    <code>{job.tex_content || '% No TikZ source available.'}</code>
                  </pre>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </BlurFade>
  );
}

export default ResultView;
