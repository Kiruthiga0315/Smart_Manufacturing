import { useState } from 'react';
import { Header } from './components/Header';
import { OEEView } from './components/OEEView';
import { BottleneckView } from './components/BottleneckView';
import { EnergyView } from './components/EnergyView';
import { QualityView } from './components/QualityView';
import { AnomalyFeed } from './components/AnomalyFeed';

function App() {
  const [machineId, setMachineId] = useState('machine-001');
  const [lineId, setLineId] = useState('line-001');
  const [batchId, setBatchId] = useState('batch-001');

  return (
    <div className="min-h-screen flex flex-col bg-slate-100">
      <Header />
      
      <main className="flex-1 p-4 flex flex-col">
        {/* Controls - interactive for supervisor */}
        <div className="bg-white p-3 rounded shadow mb-4 flex flex-wrap gap-4 items-center">
          <div className="font-semibold text-slate-700 mr-2">Filters:</div>
          <div className="flex items-center gap-2">
            <label className="text-sm text-slate-500">Machine ID</label>
            <select 
              value={machineId} 
              onChange={(e) => setMachineId(e.target.value)}
              className="border border-slate-300 rounded p-1 text-sm bg-white"
            >
              <option value="machine-001">Machine 1</option>
              <option value="machine-002">Machine 2</option>
              <option value="machine-003">Machine 3</option>
              <option value="dummy-no-data">Dummy (No Data)</option>
            </select>
          </div>
          <div className="flex items-center gap-2">
            <label className="text-sm text-slate-500">Line ID</label>
            <select 
              value={lineId} 
              onChange={(e) => setLineId(e.target.value)}
              className="border border-slate-300 rounded p-1 text-sm bg-white"
            >
              <option value="line-001">Line 1</option>
              <option value="line-002">Line 2</option>
            </select>
          </div>
          <div className="flex items-center gap-2">
            <label className="text-sm text-slate-500">Batch ID</label>
            <select 
              value={batchId} 
              onChange={(e) => setBatchId(e.target.value)}
              className="border border-slate-300 rounded p-1 text-sm bg-white"
            >
              <option value="batch-001">Batch 1</option>
              <option value="batch-002">Batch 2 (No Telemetry)</option>
            </select>
          </div>
        </div>

        {/* Dashboard Grid */}
        <div className="flex-1 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4 auto-rows-[350px]">
          <div className="lg:col-span-2">
            <OEEView machineId={machineId} />
          </div>
          <div className="lg:col-span-2">
            <BottleneckView lineId={lineId} />
          </div>
          
          <div className="lg:col-span-1">
            <EnergyView machineId={machineId} />
          </div>
          <div className="lg:col-span-1">
            <QualityView machineId={machineId} batchId={batchId} />
          </div>
          <div className="lg:col-span-2">
            <AnomalyFeed machineId={machineId} />
          </div>
        </div>
      </main>
    </div>
  );
}

export default App;
