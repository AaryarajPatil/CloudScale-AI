import React, { useState } from 'react';
import { Sidebar, type NavTab } from './components/Sidebar';
import { TopBar } from './components/TopBar';
import { useAutoScalerSocket } from './hooks/useAutoScalerSocket';
import { ComparisonPage } from './pages/ComparisonPage';
import { ControllerPage } from './pages/ControllerPage';
import { EventsPage } from './pages/EventsPage';
import { OverviewPage } from './pages/OverviewPage';
import { SimulatorPage } from './pages/SimulatorPage';
import { api } from './services/api';
import type { SimulationConfig } from './types/api';

const DEFAULT_SIM_CONFIG: SimulationConfig = {
  scenario: 'sudden_spike',
  base_rps: 20,
  peak_rps: 130,
  duration_seconds: 60,
  avg_execution_ms: 200,
  timeout_ms: 2500,
  max_queue_size: 250,
  cold_start_ms: 250,
  memory_mb: 512,
  seed: 42,
  playback_delay_ms: 150,
};

export const App: React.FC = () => {
  const [activeTab, setActiveTab] = useState<NavTab>('overview');
  const [simConfig, setSimConfig] = useState<SimulationConfig>(DEFAULT_SIM_CONFIG);
  const { summary, scalingStatus, recentEvents, connected, error, refreshAll } =
    useAutoScalerSocket();

  return (
    <div className="flex min-h-screen flex-col bg-[#070b14] text-slate-100 lg:flex-row">
      <Sidebar
        activeTab={activeTab}
        onSelect={setActiveTab}
        mode={summary?.mode ?? 'LOCAL_SIMULATION'}
      />

      <div className="flex flex-1 flex-col overflow-x-hidden">
        <TopBar
          summary={summary}
          connected={connected}
          onStart={() => api.startSimulation(simConfig).then(refreshAll)}
          onPause={() => api.pauseSimulation().then(refreshAll)}
          onResume={() => api.resumeSimulation().then(refreshAll)}
          onStop={() => api.stopSimulation().then(refreshAll)}
          onReset={() => api.resetSimulation(simConfig).then(refreshAll)}
        />

        <main className="flex-1 p-6">
          {error && (
            <div className="mb-4 rounded-xl border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-300">
              Backend connection notice: {error}. Ensure the FastAPI server is running on port 8000.
            </div>
          )}

          {activeTab === 'overview' && (
            <OverviewPage summary={summary} scalingStatus={scalingStatus} />
          )}
          {activeTab === 'simulator' && (
            <SimulatorPage
              summary={summary}
              simConfig={simConfig}
              setSimConfig={setSimConfig}
              onRefresh={refreshAll}
            />
          )}
          {activeTab === 'controller' && (
            <ControllerPage
              summary={summary}
              scalingStatus={scalingStatus}
              avgExecutionMs={simConfig.avg_execution_ms}
              onRefresh={refreshAll}
            />
          )}
          {activeTab === 'events' && <EventsPage liveEvents={recentEvents} />}
          {activeTab === 'comparison' && <ComparisonPage simConfig={simConfig} />}
        </main>
      </div>
    </div>
  );
};

export default App;
