import React, { useEffect, useState } from 'react';
import { api } from '../api';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Legend } from 'recharts';
import { format } from 'date-fns';

export const OEEView: React.FC<{ machineId: string }> = ({ machineId }) => {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lastFetched, setLastFetched] = useState<Date | null>(null);

  useEffect(() => {
    const fetchData = async () => {
      try {
        const end = new Date();
        const start = new Date(end.getTime() - 24 * 60 * 60 * 1000); // last 24h
        const res = await api.getOEE({ start, end, machine_id: machineId });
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
    const interval = setInterval(fetchData, 30000);
    return () => clearInterval(interval);
  }, [machineId]);

  if (loading && !data) return <div className="p-4 bg-white rounded shadow text-slate-500">Loading OEE data...</div>;
  if (error && !data) return <div className="p-4 bg-red-50 text-red-600 rounded shadow">Failed to load OEE: {error}</div>;

  const isNoData = data && data.has_data === false;

  const chartData = [
    {
      name: 'OEE Metrics',
      Availability: data ? Math.round(data.availability * 100) : 0,
      Performance: data ? Math.round(data.performance * 100) : 0,
      Quality: data ? Math.round(data.quality * 100) : 0,
    }
  ];

  return (
    <div className="p-4 bg-white rounded shadow h-full flex flex-col">
      <div className="flex justify-between items-center mb-4">
        <h2 className="text-lg font-bold text-slate-800">OEE Overview - {machineId}</h2>
        {lastFetched && <span className="text-xs text-slate-400">Data as of {format(lastFetched, 'HH:mm:ss')}</span>}
      </div>
      
      {error && <div className="text-xs text-red-500 mb-2">Warning: Using stale data ({error})</div>}

      {isNoData ? (
        <div className="flex-1 flex flex-col items-center justify-center text-slate-400">
          <div className="text-4xl mb-2">∅</div>
          <p>No Data Available</p>
          <p className="text-xs">No underlying readings found for this scope.</p>
        </div>
      ) : (
        <div className="flex-1 min-h-[250px]">
          <div className="text-center font-bold text-2xl mb-2 text-slate-700">
            Overall OEE: {Math.round(data.oee * 100)}%
          </div>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData}>
              <XAxis dataKey="name" />
              <YAxis domain={[0, 100]} />
              <Tooltip />
              <Legend />
              <Bar dataKey="Availability" fill="#3b82f6" />
              <Bar dataKey="Performance" fill="#10b981" />
              <Bar dataKey="Quality" fill="#8b5cf6" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
};
