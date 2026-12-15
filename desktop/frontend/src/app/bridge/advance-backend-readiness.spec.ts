import { advanceBackendReadiness } from './advance-backend-readiness';
import { BackendReadiness } from './generated/ipc-contract';

const starting: BackendReadiness = { type: 'starting' };
const ready: BackendReadiness = { type: 'ready' };
const failed: BackendReadiness = { type: 'failed', errorCode: 'nodeStartFailed' };

describe('advanceBackendReadiness', () => {
  test.each([
    [starting, ready],
    [starting, failed],
    [starting, starting],
  ])('moves on from starting to %j', (current, incoming) => {
    expect(advanceBackendReadiness(current, incoming)).toBe(incoming);
  });

  test.each([
    [ready, starting],
    [ready, failed],
    [failed, starting],
    [failed, ready],
  ])('keeps the final state %j when %j arrives later', (current, incoming) => {
    expect(advanceBackendReadiness(current, incoming)).toBe(current);
  });
});
