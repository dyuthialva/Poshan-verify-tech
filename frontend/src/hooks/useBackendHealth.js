import { useCallback, useEffect, useState } from "react";
import { getBackendHealth } from "../services/healthService";

export function useBackendHealth() {
  const [state, setState] = useState({
    loading: true,
    data: null,
    error: null,
  });

  const refresh = useCallback(async () => {
    setState((prev) => ({ ...prev, loading: true, error: null }));
    try {
      const data = await getBackendHealth();
      setState({ loading: false, data, error: null });
    } catch (err) {
      setState({
        loading: false,
        data: null,
        error: err instanceof Error ? err.message : "Unable to reach backend",
      });
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { ...state, refresh };
}
