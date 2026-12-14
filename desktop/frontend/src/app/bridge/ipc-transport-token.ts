import { InjectionToken } from '@angular/core';
import { IpcTransport } from './ipc-transport';

export const ipcTransportToken = new InjectionToken<IpcTransport>('IpcTransport');
