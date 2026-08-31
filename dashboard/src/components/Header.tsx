import React, { useEffect, useState } from 'react';
import { api } from '../api';
import { Activity, AlertTriangle, UserCircle } from 'lucide-react';

export const Header: React.FC = () => {
  const [health, setHealth] = useState<{ status: string, db: string } | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    const checkHealth = async () => {
      try {
        const res = await api.getHealth();
        setHealth(res);
        setError(res.status !== 'ok');
      } catch (err) {
        setError(true);
        setHealth(null);
      }
    };

    checkHealth();
    const interval = setInterval(checkHealth, 30000);
    return () => clearInterval(interval);
  }, []);

  return (
    <header className="bg-slate-900 text-white p-4 flex justify-between items-center">
      <div className="flex items-center gap-4">
        <h1 className="text-xl font-bold">Smart Manufacturing Intelligence</h1>
        {error ? (
          <div className="flex items-center gap-2 text-red-400 bg-red-950/50 px-3 py-1 rounded-full text-sm">
            <AlertTriangle size={16} />
            <span>Connectivity Degraded {health?.db ? `(${health.db})` : ''}</span>
          </div>
        ) : (
          <div className="flex items-center gap-2 text-green-400 bg-green-950/50 px-3 py-1 rounded-full text-sm">
            <Activity size={16} />
            <span>Systems Normal {health?.db === 'connected' ? '' : `(DB: ${health?.db})`}</span>
          </div>
        )}
      </div>
      
      <div className="flex items-center gap-4 text-sm">
        {/* TODO: Replace stub login with actual IdP integration before go-live */}
        <div className="flex items-center gap-2">
          <UserCircle size={20} />
          <span>Plant Manager (Stub Auth)</span>
        </div>
      </div>
    </header>
  );
};
