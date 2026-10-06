import React, { useState } from 'react';
import { MagicCard } from '@/components/ui/magic-card';
import { BlurFade } from '@/components/ui/blur-fade';
import { ShimmerButton } from '@/components/ui/shimmer-button';
import { Check, Copy, Download, Code, Eye, RefreshCw, FileText, Image as ImageIcon } from 'lucide-react';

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
    <BlurFade duration={0.4} blur="8px">
      <div className="result-container flex flex-col gap-6">
        {/* Header Bar */}
        <header className="result-header flex justify-between items-center p-5 sm:p-6 rounded-2xl border border-slate-800 bg-slate-900/80 backdrop-blur-md shadow-xl flex-wrap gap-4">
          <div className="header-info">
            <div className="title-row flex items-center gap-3 mb-1">
              <h2 className="text-xl font-bold text-slate-100">{job.filename || 'Hand-Drawn Sketch'}</h2>
              <span className={`text-[11px] font-semibold px-2.5 py-0.5 rounded-full border ${
                isSuccess
                  ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-400'
                  : isReview
                  ? 'bg-amber-500/10 border-amber-500/30 text-amber-400'
                  : 'bg-sky-500/10 border-sky-500/30 text-sky-400'
              }`}>
                {isSuccess ? '✓ Compiled Standalone' : isReview ? '⚠️ Needs Review' : 'Processing'}
              </span>
            </div>
            <p className="subtitle text-xs text-slate-400">
              Template: <strong className="text-slate-200">{job.matched_template}</strong> &bull; Match Score:{' '}
              <strong className="text-slate-200">{(job.similarity_score * 100).toFixed(1)}%</strong> &bull; Job ID: <code className="text-slate-400">{job.job_id}</code>
            </p>
          </div>

          <div className="header-actions flex items-center gap-2 flex-wrap">
            <button
              className="px-3.5 py-2 text-xs font-semibold rounded-lg border border-slate-700 bg-slate-800 text-slate-200 hover:bg-slate-700/80 transition-all flex items-center gap-1.5 shadow-sm active:scale-95"
              onClick={handleCopyCode}
              title="Copy LaTeX TikZ code to clipboard"
            >
              {copied ? (
                <>
                  <Check className="w-3.5 h-3.5 text-emerald-400" />
                  <span className="text-emerald-400">Copied!</span>
                </>
              ) : (
                <>
                  <Copy className="w-3.5 h-3.5 text-slate-400" />
                  <span>Copy TikZ</span>
                </>
              )}
            </button>

            <button
              className="px-3 py-2 text-xs font-semibold rounded-lg border border-slate-700 bg-slate-900/60 text-slate-200 hover:border-slate-600 hover:bg-slate-800 transition-all flex items-center gap-1.5 disabled:opacity-40 disabled:cursor-not-allowed shadow-sm active:scale-95"
              onClick={() => handleDownload('tex', `${job.job_id}.tex`)}
              disabled={!job.tex_url && !job.tex_content}
              title="Download TikZ LaTeX source (.tex)"
            >
              <Code className="w-3.5 h-3.5 text-sky-400" />
              <span>{downloading === 'tex' ? '...' : '.tex'}</span>
            </button>

            <button
              className="px-3 py-2 text-xs font-semibold rounded-lg border border-slate-700 bg-slate-900/60 text-slate-200 hover:border-slate-600 hover:bg-slate-800 transition-all flex items-center gap-1.5 disabled:opacity-40 disabled:cursor-not-allowed shadow-sm active:scale-95"
              onClick={() => handleDownload('pdf', `${job.job_id}.pdf`)}
              disabled={!job.pdf_url}
              title="Download Standalone PDF (.pdf)"
            >
              <FileText className="w-3.5 h-3.5 text-indigo-400" />
              <span>{downloading === 'pdf' ? '...' : '.pdf'}</span>
            </button>

            <button
              className="px-3 py-2 text-xs font-semibold rounded-lg border border-slate-700 bg-slate-900/60 text-slate-200 hover:border-slate-600 hover:bg-slate-800 transition-all flex items-center gap-1.5 disabled:opacity-40 disabled:cursor-not-allowed shadow-sm active:scale-95"
              onClick={() => handleDownload('png', `${job.job_id}.png`)}
              disabled={!job.png_url && !job.svg_content && !job.svg_url}
              title="Download High-Resolution Image (.png)"
            >
              <ImageIcon className="w-3.5 h-3.5 text-purple-400" />
              <span>{downloading === 'png' ? '...' : '.png'}</span>
            </button>

            <button
              className="px-4 py-2 text-xs font-semibold rounded-lg bg-sky-500 hover:bg-sky-400 text-slate-950 font-bold transition-all flex items-center gap-1.5 disabled:opacity-40 disabled:cursor-not-allowed shadow-[0_0_15px_rgba(14,165,233,0.3)] active:scale-95"
              onClick={() => handleDownload('svg', `${job.job_id}.svg`)}
              disabled={!job.svg_url && !job.svg_content}
              title="Download Scalable Vector Graphic (.svg)"
            >
              <Download className="w-3.5 h-3.5" />
              <span>{downloading === 'svg' ? 'Downloading...' : '.svg'}</span>
            </button>

            <button
              className="px-3 py-2 text-xs font-semibold rounded-lg border border-sky-500/30 bg-sky-500/10 text-sky-400 hover:bg-sky-500/20 transition-all ml-2"
              onClick={onReset}
            >
              + New Sketch
            </button>
          </div>
        </header>

        {/* Review Warning if any */}
        {isReview && (
          <div className="p-4 rounded-xl border border-amber-500/40 bg-amber-950/30 text-amber-200">
            <div className="font-bold text-sm mb-1 flex items-center gap-2">
              <span>⚠️</span>
              <span>LaTeX Standalone Compilation Note</span>
            </div>
            <p className="text-xs text-amber-300/80 mb-2">
              The diagram topology was validated, but standalone TeX compilation encountered issues after 3 attempts.
            </p>
            {job.error_log && (
              <pre className="p-3 rounded-lg bg-slate-950/80 border border-slate-800 text-[11px] font-mono overflow-x-auto text-amber-200/90">
                {job.error_log}
              </pre>
            )}
          </div>
        )}

        {/* Side-by-Side Comparison Area with MagicCard Containers */}
        <div className="comparison-grid grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Left: Original / Cleaned Sketch Card */}
          <MagicCard
            gradientColor="#0ea5e9"
            gradientSize={240}
            gradientOpacity={0.16}
            className="rounded-2xl border border-slate-800 bg-slate-900/60 overflow-hidden shadow-xl flex flex-col"
          >
            <div className="card-header flex justify-between items-center px-5 py-3.5 border-b border-slate-800 bg-slate-900/80">
              <div className="card-title-group flex items-center gap-2">
                <span className="text-lg">📷</span>
                <span className="font-semibold text-sm text-slate-200">Hand-Drawn Sketch</span>
              </div>
              <div className="card-actions flex items-center gap-2">
                {job.cleaned_url && (
                  <div className="pill-toggle inline-flex rounded-full p-0.5 bg-slate-950 border border-slate-800 text-[11px]">
                    <button
                      className={`px-3 py-1 rounded-full font-medium transition-all ${
                        !showCleaned ? 'bg-slate-800 text-slate-100 shadow-sm' : 'text-slate-400 hover:text-slate-200'
                      }`}
                      onClick={() => setShowCleaned(false)}
                    >
                      Raw Photo
                    </button>
                    <button
                      className={`px-3 py-1 rounded-full font-medium transition-all ${
                        showCleaned ? 'bg-slate-800 text-slate-100 shadow-sm' : 'text-slate-400 hover:text-slate-200'
                      }`}
                      onClick={() => setShowCleaned(true)}
                    >
                      Deskewed & Deruled
                    </button>
                  </div>
                )}
                <button
                  className="px-2.5 py-1 rounded-full bg-slate-800 hover:bg-slate-700 text-slate-300 text-[11px] font-medium border border-slate-700 transition-colors"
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

            <div className="img-container p-6 flex items-center justify-center min-h-[520px] bg-slate-950/50">
              <img
                src={showCleaned && job.cleaned_url ? job.cleaned_url : job.original_url}
                alt="Hand-drawn diagram sketch"
                className="max-h-[520px] max-w-full object-contain rounded-lg shadow-md"
              />
            </div>
          </MagicCard>

          {/* Right: Rendered OpenTikZ Vector / Code Card */}
          <MagicCard
            gradientColor="#818cf8"
            gradientSize={240}
            gradientOpacity={0.16}
            className="rounded-2xl border border-slate-800 bg-slate-900/60 overflow-hidden shadow-xl flex flex-col"
          >
            <div className="card-header flex justify-between items-center px-5 py-3.5 border-b border-slate-800 bg-slate-900/80">
              <div className="card-title-group flex items-center gap-2">
                <span className="text-lg">🎨</span>
                <span className="font-semibold text-sm text-slate-200">Compiled OpenTikZ Output</span>
              </div>

              <div className="view-mode-tabs inline-flex rounded-full p-0.5 bg-slate-950 border border-slate-800 text-[11px]">
                <button
                  className={`px-3 py-1 rounded-full font-medium transition-all ${
                    activeTab === 'svg' ? 'bg-sky-500/20 text-sky-400 border border-sky-500/30' : 'text-slate-400 hover:text-slate-200'
                  }`}
                  onClick={() => setActiveTab('svg')}
                >
                  Vector SVG
                </button>
                <button
                  className={`px-3 py-1 rounded-full font-medium transition-all ${
                    activeTab === 'tex' ? 'bg-sky-500/20 text-sky-400 border border-sky-500/30' : 'text-slate-400 hover:text-slate-200'
                  }`}
                  onClick={() => setActiveTab('tex')}
                >
                  TikZ Code
                </button>
              </div>
            </div>

            <div className="output-content p-6 flex-1 flex flex-col min-h-[520px] bg-slate-950/50">
              {activeTab === 'svg' ? (
                <div className="svg-wrapper flex-1 flex items-center justify-center overflow-auto">
                  {job.svg_content ? (
                    <div
                      className="rendered-svg-target max-h-[520px] w-full flex items-center justify-center [&_svg]:max-h-[500px] [&_svg]:w-auto [&_svg]:drop-shadow-lg"
                      dangerouslySetInnerHTML={{ __html: job.svg_content }}
                    />
                  ) : job.svg_url ? (
                    <img src={job.svg_url} alt="Rendered OpenTikZ SVG" className="max-h-[500px] w-auto drop-shadow-lg" />
                  ) : (
                    <div className="text-slate-500 text-xs flex items-center gap-2">
                      <RefreshCw className="w-4 h-4 animate-spin" />
                      Generating vector SVG preview...
                    </div>
                  )}
                </div>
              ) : (
                <div className="code-viewer-wrapper flex-1 bg-slate-950 p-4 rounded-xl border border-slate-800/80 overflow-auto font-mono text-xs text-sky-300">
                  <pre className="whitespace-pre">
                    <code>{job.tex_content || '% No TikZ source available.'}</code>
                  </pre>
                </div>
              )}
            </div>
          </MagicCard>
        </div>
      </div>
    </BlurFade>
  );
}

export default ResultView;
