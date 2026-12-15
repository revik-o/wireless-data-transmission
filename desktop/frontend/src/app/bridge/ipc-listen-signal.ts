import { Observable, filter, map } from 'rxjs';

export type IpcListenSignal<Payload> =
  { readonly kind: 'registered' } | { readonly kind: 'event'; readonly payload: Payload };

export function payloadsOf<Payload>(
  signals: Observable<IpcListenSignal<Payload>>,
): Observable<Payload> {
  return signals.pipe(
    filter(
      (signal): signal is { readonly kind: 'event'; readonly payload: Payload } =>
        signal.kind === 'event',
    ),
    map((signal) => signal.payload),
  );
}
