import { BackendReadiness } from './generated/ipc-contract';

export function advanceBackendReadiness(
  current: BackendReadiness,
  incoming: BackendReadiness,
): BackendReadiness {
  return current.type === 'starting' ? incoming : current;
}
