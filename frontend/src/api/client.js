import axios from 'axios';

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1').replace(/\/$/, '');

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
});

export const researchApi = {
  startResearch: async (payload) => {
    const { data } = await apiClient.post('/research/start', payload);
    return data;
  },
  listSessions: async (limit = 50) => {
    const { data } = await apiClient.get('/research', { params: { limit } });
    return data;
  },
  getSession: async (sessionId) => {
    const { data } = await apiClient.get(`/research/${sessionId}`);
    return data;
  },
  getStatus: async (sessionId) => {
    const { data } = await apiClient.get(`/research/${sessionId}/status`);
    return data;
  },
  getAgents: async (sessionId) => {
    const { data } = await apiClient.get(`/research/${sessionId}/agents`);
    return data;
  },
  getSources: async (sessionId) => {
    const { data } = await apiClient.get(`/research/${sessionId}/sources`);
    return data;
  },
  getFindings: async (sessionId) => {
    const { data } = await apiClient.get(`/research/${sessionId}/findings`);
    return data;
  },
  getVerification: async (sessionId) => {
    const { data } = await apiClient.get(`/research/${sessionId}/verification`);
    return data;
  },
  getSessionReport: async (sessionId) => {
    const { data } = await apiClient.get(`/research/${sessionId}/report`);
    return data;
  },
  deleteSession: async (sessionId) => {
    const { data } = await apiClient.delete(`/research/${sessionId}`);
    return data;
  },
  getStreamUrl: (sessionId) => `${API_BASE_URL}/research/${sessionId}/stream`,
};

export const reportsApi = {
  listReports: async (limit = 50) => {
    const { data } = await apiClient.get('/reports', { params: { limit } });
    return data;
  },
  getReport: async (reportId) => {
    const { data } = await apiClient.get(`/reports/${reportId}`);
    return data;
  },
  getDownloadUrl: (reportId) => `${API_BASE_URL}/reports/${reportId}/download`,
};

