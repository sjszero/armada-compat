import { useCallback, useSyncExternalStore } from 'react';
import { readUiState, setUiState, subscribeUiState } from './uiState';
import type { UiState } from './uiState';
export function useUiState<K extends keyof UiState>(key:K) {
 const snapshot=useCallback(()=>readUiState()[key],[key]);
 const value=useSyncExternalStore(subscribeUiState,snapshot);
 const setValue=useCallback((action:UiState[K]|((previous:UiState[K])=>UiState[K]))=>setUiState(key,action),[key]);
 return [value,setValue] as const;
}
