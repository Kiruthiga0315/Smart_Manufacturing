import { formatISO } from 'date-fns';

const API_KEY = 'test-key-123'; // TODO: Replace with real IdP token in production

async function fetchApi<T>(endpoint: string, params: Record<string, any> = {}): Promise<T> {
  const url = new URL('/api' + endpoint, window.location.origin);
  Object.entries(params).forEach(([key, value]) => {
    if (value instanceof Date) {
      url.searchParams.append(key, formatISO(value));
    } else if (value !== undefined) {
      url.searchParams.append(key, String(value));
    }
  });

  const response = await fetch(url.toString(), {
    headers: {
      'X-API-Key': API_KEY,
    }
  });

  if (!response.ok) {
    let errorDetail = 'API Error';
    try {
      const errData = await response.json();
      errorDetail = errData.detail || errorDetail;
    } catch (e) {
      // Ignore JSON parse error on non-JSON response
    }
    throw new Error(errorDetail);
  }

  return response.json();
}

export const api = {
  getHealth: () => fetchApi<{ status: string, db: string }>('/health'),
  getOEE: (params: { start: Date, end: Date, machine_id?: string, line_id?: string }) => fetchApi<any>('/oee', params),
  getQuality: (params: { machine_id: string, batch_id: string }) => fetchApi<any>('/quality-prediction', params),
  getAnomalies: (params: { machine_id: string, start: Date, end: Date }) => fetchApi<any[]>('/anomalies', params),
  getBottleneck: (params: { line_id: string, start: Date, end: Date }) => fetchApi<any>('/bottleneck', params),
  getEnergy: (params: { machine_id: string, start: Date, end: Date }) => fetchApi<any>('/energy', params),
};
