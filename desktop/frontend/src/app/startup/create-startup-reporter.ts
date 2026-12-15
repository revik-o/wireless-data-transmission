import { isTauri } from '@tauri-apps/api/core';
import { TauriIpcTransport } from '../bridge/tauri-ipc-transport';
import { DiscardingIpcTransport } from './discarding-ipc-transport';
import { StartupReporter } from './startup-reporter';

export function createStartupReporter(): StartupReporter {
  return new StartupReporter(isTauri() ? new TauriIpcTransport() : new DiscardingIpcTransport());
}
