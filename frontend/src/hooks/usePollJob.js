import { useState, useEffect, useRef } from 'react';

/**
 * Custom React hook to poll job status every 2s until completion or review status.
 *
 * @param {string|null} jobId - Unique job ID to track
 * @param {boolean} enabled - Whether polling is active
 * @param {number} pollIntervalMs - Polling interval in ms (default 2000)
 */
export function usePollJob(jobId, enabled = true, pollIntervalMs = 2000) {
  const [job, setJob] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const intervalRef = useRef(null);

  useEffect(() => {
    if (!jobId || !enabled) {
      if (intervalRef.current) clearInterval(intervalRef.current);
      return;
    }

    let isMounted = true;
    setLoading(true);

    const fetchJobStatus = async () => {
      try {
        const response = await fetch(`/jobs/${jobId}`);
        if (!response.ok) {
          throw new Error(`Failed to fetch status: HTTP ${response.status}`);
        }
        const data = await response.json();
        
        if (isMounted) {
          setJob(data);
          setError(null);
          
          // Stop polling on terminal states
          if (data.status === 'done' || data.status === 'needs_manual_review' || data.status === 'failed') {
            setLoading(false);
            if (intervalRef.current) {
              clearInterval(intervalRef.current);
              intervalRef.current = null;
            }
          }
        }
      } catch (err) {
        if (isMounted) {
          setError(err.message);
        }
      }
    };

    // Initial fetch immediately
    fetchJobStatus();

    // Start 2s polling interval
    intervalRef.current = setInterval(fetchJobStatus, pollIntervalMs);

    return () => {
      isMounted = false;
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
      }
    };
  }, [jobId, enabled, pollIntervalMs]);

  return {
    job,
    loading,
    error,
    isDone: job?.status === 'done',
    isReview: job?.status === 'needs_manual_review',
    refetch: () => {
      if (jobId) {
        fetch(`/jobs/${jobId}`)
          .then((res) => res.json())
          .then((data) => setJob(data))
          .catch((e) => setError(e.message));
      }
    }
  };
}

export default usePollJob;
