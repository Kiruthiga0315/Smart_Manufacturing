import React, { useEffect, useState } from 'react';
import { api } from '../api';
import { format, parseISO } from 'date-fns';

export const AnomalyFeed: React.FC<{ machineId: string }> = ({ machineId }) => {
  const [data, setData] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lastFetched, setLastFetched] = useState<Date | null>(null);

  useEffect(() => {
    const fetchData = async () => {
      try {
        const end = new Date();
        const start = new Date(end.getTime() - 24 * 60 * 60 * 1000);
        const res = await api.getAnomalies({ start, end, machine_id: machineId });
        setData(res);
        setLastFetched(new Date());
        setError(null);
      } catch (err: any) {
        setError(err.message || 'API Unreachable');
      } finally {
        setLoading(false);
      }
    };

    fetchData();
    const interval = setInterval(fetchData, 10000); // 10s per prompt
    return () => clearInterval(interval);
  }, [machineId]);

  if (loading && data.length === 0) return <div className="p-4 bg-white rounded shadow text-slate-500">Loading anomalies...</div>;
  if (error && data.length === 0) return <div className="p-4 bg-red-50 text-red-600 rounded shadow">Failed to load Anomalies: {error}</div>;

  const isNoData = data.length === 0;

  return (
    <div className="p-4 bg-white rounded shadow h-full flex flex-col">
      <div className="flex justify-between items-center mb-4">
        <h2 className="text-lg font-bold text-slate-800">Anomaly Feed - {machineId}</h2>
        {lastFetched && <span className="text-xs text-slate-400">Data as of {format(lastFetched, 'HH:mm:ss')}</span>}
      </div>
      
      {error && <div className="text-xs text-red-500 mb-2">Warning: Using stale data ({error})</div>}

      {isNoData ? (
        <div className="flex-1 flex flex-col items-center justify-center text-slate-400">
          <div className="text-4xl mb-2">✓</div>
          <p>No Anomalies Detected</p>
          <p className="text-xs">System operating normally.</p>
        </div>
      ) : (
        <div className="flex-1 overflow-auto">
          <table className="w-full text-sm text-left">
            <thead className="text-xs text-slate-500 uppercase bg-slate-50">
              <tr>
                <th className="px-4 py-2">Time</th>
                <th className="px-4 py-2">Tag</th>
                <th className="px-4 py-2">Score</th>
                <th className="px-4 py-2">Value</th>
              </tr>
            </thead>
            <tbody>
              {data.map((row, i) => (
                <tr key={i} className="border-b">
                  <td className="px-4 py-2 whitespace-nowrap">{format(parseISO(row.timestamp), 'HH:mm:ss')}</td>
                  <td className="px-4 py-2 font-mono text-xs">{row.tag_id}</td>
                  <td className="px-4 py-2">
                    <span className={`px-2 py-1 rounded text-white ${row.anomaly_score > 0.8 ? 'bg-red-500' : 'bg-orange-400'}`}>
                      {row.anomaly_score.toFixed(2)}
                    </span>
                  </td>
                  <td className="px-4 py-2">{row.raw_value.toFixed(2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
