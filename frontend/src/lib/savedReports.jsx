import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';

const STORAGE_KEY = 'astra_saved_reports';

const SavedReportsContext = createContext(null);

function readStored() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export function SavedReportsProvider({ children }) {
  const [saved, setSaved] = useState(() => readStored());

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(saved));
    } catch {
      // ignore quota errors
    }
  }, [saved]);

  const isSaved = useCallback((reportId) => saved.some((r) => r.id === reportId), [saved]);

  const saveReport = useCallback((report) => {
    setSaved((prev) => {
      if (prev.some((r) => r.id === report.id)) return prev;
      const entry = {
        id: report.id,
        session_id: report.session_id,
        title: report.title || 'Untitled Report',
        executive_summary: report.executive_summary || '',
        savedAt: new Date().toISOString(),
        created_at: report.created_at || null,
        total_claims_count: report.total_claims_count || 0,
        verified_claims_count: report.verified_claims_count || 0,
      };
      return [entry, ...prev];
    });
  }, []);

  const removeReport = useCallback((reportId) => {
    setSaved((prev) => prev.filter((r) => r.id !== reportId));
  }, []);

  const toggleReport = useCallback((report) => {
    setSaved((prev) => {
      if (prev.some((r) => r.id === report.id)) {
        return prev.filter((r) => r.id !== report.id);
      }
      const entry = {
        id: report.id,
        session_id: report.session_id,
        title: report.title || 'Untitled Report',
        executive_summary: report.executive_summary || '',
        savedAt: new Date().toISOString(),
        created_at: report.created_at || null,
        total_claims_count: report.total_claims_count || 0,
        verified_claims_count: report.verified_claims_count || 0,
      };
      return [entry, ...prev];
    });
  }, []);

  const value = useMemo(() => ({ saved, isSaved, saveReport, removeReport, toggleReport }), [saved, isSaved, saveReport, removeReport, toggleReport]);

  return <SavedReportsContext.Provider value={value}>{children}</SavedReportsContext.Provider>;
}

export function useSavedReports() {
  const ctx = useContext(SavedReportsContext);
  if (!ctx) throw new Error('useSavedReports must be used within SavedReportsProvider');
  return ctx;
}
