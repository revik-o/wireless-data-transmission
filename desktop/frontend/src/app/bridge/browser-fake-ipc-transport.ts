import { Injectable } from '@angular/core';
import { Observable, Subject, map, startWith, throwError } from 'rxjs';
import { IpcArgument, IpcTransport } from './ipc-transport';
import { IpcError } from './ipc-error';
import { IpcListenSignal } from './ipc-listen-signal';

export type FakeCommandHandler = (argument: IpcArgument) => unknown;
export type FakeStreamProducer = (argument: IpcArgument) => Observable<unknown>;

@Injectable({ providedIn: 'root' })
export class BrowserFakeIpcTransport implements IpcTransport {
  private readonly commandHandlers = new Map<string, FakeCommandHandler>();
  private readonly streamProducers = new Map<string, FakeStreamProducer>();
  private readonly eventSubjects = new Map<string, Subject<unknown>>();

  respondTo(commandName: string, handler: FakeCommandHandler): void {
    this.commandHandlers.set(commandName, handler);
  }

  respondToStream(commandName: string, producer: FakeStreamProducer): void {
    this.streamProducers.set(commandName, producer);
  }

  publish(eventName: string, payload: unknown): void {
    this.eventSubjectFor(eventName).next(payload);
  }

  failEvent(eventName: string, cause: unknown): void {
    const eventSubject = this.eventSubjectFor(eventName);
    this.eventSubjects.delete(eventName);
    eventSubject.error(cause);
  }

  async invoke<Result>(commandName: string, argument: IpcArgument = {}): Promise<Result> {
    const handler = this.commandHandlers.get(commandName);
    if (handler === undefined) {
      throw new IpcError(commandName, 'unknown command');
    }
    try {
      return (await handler(argument)) as Result;
    } catch (cause) {
      throw IpcError.fromCause(commandName, cause);
    }
  }

  listen<Payload>(eventName: string): Observable<Payload> {
    return this.eventSubjectFor(eventName).asObservable() as Observable<Payload>;
  }

  listenWithRegistration<Payload>(eventName: string): Observable<IpcListenSignal<Payload>> {
    return this.listen<Payload>(eventName).pipe(
      map((payload): IpcListenSignal<Payload> => ({ kind: 'event', payload })),
      startWith<IpcListenSignal<Payload>>({ kind: 'registered' }),
    );
  }

  stream<Message>(commandName: string, argument: IpcArgument = {}): Observable<Message> {
    const producer = this.streamProducers.get(commandName);
    if (producer === undefined) {
      return throwError(() => new IpcError(commandName, 'unknown command'));
    }
    return producer(argument) as Observable<Message>;
  }

  private eventSubjectFor(eventName: string): Subject<unknown> {
    const existingSubject = this.eventSubjects.get(eventName);
    if (existingSubject !== undefined) {
      return existingSubject;
    }
    const createdSubject = new Subject<unknown>();
    this.eventSubjects.set(eventName, createdSubject);
    return createdSubject;
  }
}
