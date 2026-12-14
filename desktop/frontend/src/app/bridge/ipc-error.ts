export class IpcError extends Error {
  override readonly name = 'IpcError';

  constructor(
    readonly operationName: string,
    readonly detail: string,
    options?: ErrorOptions,
  ) {
    super(`${operationName}: ${detail}`, options);
  }

  static fromCause(operationName: string, cause: unknown): IpcError {
    if (cause instanceof IpcError) {
      return cause;
    }
    return new IpcError(operationName, IpcError.describeCause(cause), { cause });
  }

  private static describeCause(cause: unknown): string {
    if (typeof cause === 'string') {
      return cause;
    }
    if (cause instanceof Error) {
      return cause.message;
    }
    return IpcError.serialize(cause);
  }

  private static serialize(cause: unknown): string {
    try {
      return JSON.stringify(cause) ?? String(cause);
    } catch {
      return String(cause);
    }
  }
}
