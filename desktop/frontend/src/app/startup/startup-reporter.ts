import { InjectionToken } from '@angular/core';
import { FrontendStartupMark } from '../bridge/generated/ipc-contract';
import { ipcCommandNames } from '../bridge/ipc-command-names';
import { IpcArgument, IpcTransport } from '../bridge/ipc-transport';

const microsecondsPerMillisecond = 1_000;

export class StartupReporter {
  private applicationBootstrapped = false;
  private failureReported = false;

  constructor(private readonly ipcTransport: IpcTransport) {}

  reportMark(mark: FrontendStartupMark): void {
    if (mark === 'applicationBootstrapped') {
      this.applicationBootstrapped = true;
    }
    this.send(ipcCommandNames.reportFrontendStartupMark, { mark });
  }

  reportFirstContentfulPaint(
    paintStartTimeMilliseconds: number,
    reportedAtMilliseconds: number,
  ): void {
    this.send(ipcCommandNames.reportFirstContentfulPaint, {
      report: {
        paintStartTimeMicroseconds: toMicroseconds(paintStartTimeMilliseconds),
        reportedAtMicroseconds: toMicroseconds(reportedAtMilliseconds),
      },
    });
  }

  reportContentSecurityPolicyViolation(violatedDirective: string, blockedResource: string): void {
    this.send(ipcCommandNames.reportContentSecurityPolicyViolation, {
      report: { violatedDirective, blockedResource },
    });
  }

  reportFailure(errorMessage: string): void {
    if (this.applicationBootstrapped || this.failureReported) {
      return;
    }
    this.failureReported = true;
    this.send(ipcCommandNames.reportFrontendStartupFailure, { report: { errorMessage } });
  }

  private send(commandName: string, argument: IpcArgument): void {
    this.ipcTransport.invoke(commandName, argument).catch(() => undefined);
  }
}

function toMicroseconds(milliseconds: number): number {
  return Math.max(0, Math.round(milliseconds * microsecondsPerMillisecond));
}

export const startupReporterToken = new InjectionToken<StartupReporter>('StartupReporter');
