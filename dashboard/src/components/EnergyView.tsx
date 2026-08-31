import React, { useEffect, useState } from 'react';
import { api } from '../api';
import { format } from 'date-fns';
import { AlertTriangle } from 'lucide-react';

export const EnergyView: React.FC<{ machineId: string }> = ({ machineId }) => {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lastFetched, setLastFetched] = useState<Date | null>(null);

  useEffect(() => {
    const fetchData = async () => {
      try {
        const end = new Date();
        const start = new Date(end.getTime() - 24 * 60 * 60 * 1000);
        const res = await api.getEnergy({ start, end, machine_id: machineId });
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

  if (loading && !data) return <div className="p-4 bg-white rounded shadow text-slate-500">Loading energy data...</div>;
  if (error && !data) return <div className="p-4 bg-red-50 text-red-600 rounded shadow">Failed to load Energy: {error}</div>;

  const isNoData = data && data.has_data === false;

  return (
    <div className="p-4 bg-white rounded shadow h-full flex flex-col">
      <div className="flex justify-between items-center mb-4">
        <h2 className="text-lg font-bold text-slate-800">Energy - {machineId}</h2>
        {lastFetched && <span className="text-xs text-slate-400">Data as of {format(lastFetched, 'HH:mm:ss')}</span>}
      </div>
      
      {error && <div className="text-xs text-red-500 mb-2">Warning: Using stale data ({error})</div>}

      {isNoData ? (
        <div className="flex-1 flex flex-col items-center justify-center text-slate-400">
          <div className="text-4xl mb-2">∅</div>
          <p>No Data Available</p>
          <p className="text-xs">No production or energy data found.</p>
        </div>
      ) : (
        <div className="flex-1 flex flex-col items-center justify-center">
          
          <div className="text-5xl font-bold text-slate-700 mb-2">
            {data.energy_per_unit != null ? data.energy_per_unit.toFixed(2) : '-'} <span className="text-xl font-normal text-slate-500">kWh/unit</span>
          </div>
          
          <div className="text-slate-500 mb-4">
            Total: {data.total_energy_kwh.toFixed(1)} kWh | Units: {data.total_units_produced}
          </div>

          {data.is_waste_flagged && (
            <div className="flex items-center gap-2 text-amber-700 bg-amber-50 p-3 rounded w-full border border-amber-200">
              <AlertTriangle size={24} />
              <div>
                <strong>Waste Flagged</strong>
                <div className="text-sm">Energy per unit is trending up without output increase.</div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
