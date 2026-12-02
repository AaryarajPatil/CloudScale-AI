import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from '../services/api';
import type {
  MetricsSummary,
  ScalingEvent,
  ScalingStatusResponse,
} from '../types/api';

interface WsPayload {
  type: string;
  summary: MetricsSummary;
  scaling_status: ScalingStatusResponse;
  recent_events: ScalingEvent[];
}

export function useAutoScalerSocket() {
  const [summary, setSummary] = useState<MetricsSummary | null>(null);
  const [scalingStatus, setScalingStatus] = useState<ScalingStatusResponse | null>(null);
  const [recentEvents, setRecentEvents] = useState<ScalingEvent[]>([]);
  const [connected, setConnected] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const retryTimer = useRef<number | null>(null);

  const refreshAll = useCallback(async () => {
    try {
      const [m, s, ev] = await Promise.all([
        api.getMetrics(),
        api.getScalingStatus(),
        api.getScalingEvents(undefined, true),
      ]);
      setSummary(m);
      setScalingStatus(s);
      setRecentEvents(ev);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to reach backend API');
    }
  }, []);

  useEffect(() => {
    let unmounted = false;

    const connect = () => {
      if (unmounted) return;
      const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
      const wsUrl = `${protocol}//${window.location.host}/ws/metrics`;
      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      ws.onopen = () => {
        if (unmounted) return;
        setConnected(true);
        setError(null);
      };

      ws.onmessage = (event) => {
        if (unmounted) return;
        try {
          const payload = JSON.parse(event.data) as WsPayload;
          if (payload.type === 'metrics_update') {
            setSummary(payload.summary);
            setScalingStatus(payload.scaling_status);
            setRecentEvents(payload.recent_events ?? []);
          }
        } catch {
          // ignore malformed messages
        }
      };

      ws.onclose = () => {
        if (unmounted) return;
        setConnected(false);
        retryTimer.current = window.setTimeout(connect, 2000);
      };

      ws.onerror = () => {
        ws.close();
      };
    };

    refreshAll();
    connect();

    return () => {
      unmounted = true;
      if (retryTimer.current !== null) {
        window.clearTimeout(retryTimer.current);
      }
      wsRef.current?.close();
    };
  }, [refreshAll]);

  return {
    summary,
    scalingStatus,
    recentEvents,
    connected,
    error,
    refreshAll,
  };
}
