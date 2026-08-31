import React, { useEffect, useState } from 'react';
import { api } from '../api';
import { format } from 'date-fns';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts';

export const BottleneckView: React.FC<{ lineId: string }> = ({ lineId }) => {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lastFetched, setLastFetched] = useState<Date | null>(null);

  useEffect(() => {
    const fetchData = async () => {
      try {
        const end = new Date();
        const start = new Date(end.getTime() - 24 * 60 * 60 * 1000);
        const res = await api.getBottleneck({ start, end, line_id: lineId });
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
    const interval = setInterval(fetchData, 60000); // 1m is fine for bottleneck
    return () => clearInterval(interval);
  }, [lineId]);

  if (loading && !data) return <div className="p-4 bg-white rounded shadow text-slate-500">Loading bottleneck data...</div>;
  if (error && !data) return <div className="p-4 bg-red-50 text-red-600 rounded shadow">Failed to load Bottleneck: {error}</div>;

  const isNoData = !data || data.has_data === false;

  const chartData = data?.utilization_by_machine?.map((m: any) => ({
    name: m.machine_id,
    PerformanceRate: Math.round(m.performance_rate * 100),
  })) || [];

  return (
    <div className="p-4 bg-white rounded shadow h-full flex flex-col">
      <div className="flex justify-between items-center mb-4">
        <h2 className="text-lg font-bold text-slate-800">Bottleneck - {lineId}</h2>
        {lastFetched && <span className="text-xs text-slate-400">Data as of {format(lastFetched, 'HH:mm:ss')}</span>}
      </div>
      
      {error && <div className="text-xs text-red-500 mb-2">Warning: Using stale data ({error})</div>}

      {isNoData ? (
        <div className="flex-1 flex flex-col items-center justify-center text-slate-400">
          <div className="text-4xl mb-2">∅</div>
          <p>No Data Available</p>
          <p className="text-xs">No production data for this line.</p>
        </div>
      ) : (
        <div className="flex-1 flex flex-col">
          <div className="mb-4 p-3 bg-rose-50 border border-rose-200 rounded text-rose-800">
            <strong>Constraining Machine: </strong> {data.bottleneck_machine_id}
            <div className="text-sm">Lowest performance rate on the line.</div>
          </div>
          
          <div className="flex-1 min-h-[200px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} layout="vertical" margin={{ top: 5, right: 30, left: 20, bottom: 5 }}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis type="number" domain={[0, 150]} />
                <YAxis dataKey="name" type="category" width={80} />
                <Tooltip />
                <Bar dataKey="PerformanceRate" fill="#f43f5e" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}
    </div>
  );
};
