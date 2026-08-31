import React, { useEffect, useState } from 'react';
import { api } from '../api';
import { format } from 'date-fns';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts';

export const QualityView: React.FC<{ machineId: string, batchId: string }> = ({ machineId, batchId }) => {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lastFetched, setLastFetched] = useState<Date | null>(null);

  useEffect(() => {
    const fetchData = async () => {
      try {
        const res = await api.getQuality({ machine_id: machineId, batch_id: batchId });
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
    const interval = setInterval(fetchData, 60000);
    return () => clearInterval(interval);
  }, [machineId, batchId]);

  if (loading && !data) return <div className="p-4 bg-white rounded shadow text-slate-500">Loading quality data...</div>;
  if (error && !data) return <div className="p-4 bg-red-50 text-red-600 rounded shadow">Failed to load Quality: {error}</div>;

  // The API returns a prediction based on zeros if no telemetry data yet.
  // "defect_probability=0.15" is mock fallback, but let's check for actual zero baseline
  const isNoData = data && data.has_data === false;

  const chartData = data?.top_features?.map((f: any) => ({
    name: f.feature || f.feature_name,
    Importance: f.importance || f.contribution
  })) || [];

  return (
    <div className="p-4 bg-white rounded shadow h-full flex flex-col">
      <div className="flex justify-between items-center mb-4">
        <h2 className="text-lg font-bold text-slate-800">Quality Prediction - {machineId}</h2>
        {lastFetched && <span className="text-xs text-slate-400">Data as of {format(lastFetched, 'HH:mm:ss')}</span>}
      </div>
      
      {error && <div className="text-xs text-red-500 mb-2">Warning: Using stale data ({error})</div>}

      {isNoData ? (
        <div className="flex-1 flex flex-col items-center justify-center text-slate-400">
          <div className="text-4xl mb-2">∅</div>
          <p>No Data Available</p>
          <p className="text-xs">No telemetry available for this batch.</p>
        </div>
      ) : (
        <div className="flex-1 flex flex-col">
          <div className="text-center mb-4">
            <div className="text-sm text-slate-500 uppercase tracking-wider">Defect Probability</div>
            <div className={`text-4xl font-bold ${data.defect_probability > 0.1 ? 'text-red-500' : 'text-green-500'}`}>
              {(data.defect_probability * 100).toFixed(1)}%
            </div>
          </div>
          
          <div className="text-sm font-bold text-slate-600 mb-2">Top Contributing Features</div>
          <div className="flex-1 min-h-[150px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} layout="vertical" margin={{ top: 5, right: 30, left: 40, bottom: 5 }}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis type="number" />
                <YAxis dataKey="name" type="category" />
                <Tooltip />
                <Bar dataKey="Importance" fill="#6366f1" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}
    </div>
  );
};
