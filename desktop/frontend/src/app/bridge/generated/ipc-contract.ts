export type ApplicationInformation = {
	version: string,
	platform: ApplicationPlatform,
};

export type ApplicationPlatform = "windows" | "linux";

export type BackendReadiness = { type: "starting" } | { type: "ready" } | { type: "failed"; errorCode: string };

export type CommandFailure = {
	errorCode: string,
	detail: string,
};

export type ContentSecurityPolicyViolationReport = {
	violatedDirective: string,
	blockedResource: string,
};

export type FirstContentfulPaintReport = {
	paintStartTimeMicroseconds: number,
	reportedAtMicroseconds: number,
};

export type FrontendStartupFailureReport = {
	errorMessage: string,
};

export type FrontendStartupMark = "translationsLoaded" | "applicationBootstrapped" | "titleBarRendered" | "mainInterfaceInteractive";

export type SendFilesRequest = {
	peerFingerprint: string,
	filePaths: string[],
	displayTitle?: string | null,
};

export type TransferProgressMessage = {
	transferIdentifier: string,
	transferredBytes: number,
	totalBytes: number,
	speedBytesPerSecond: number,
};

export type TransferState = { type: "queued" } | { type: "inProgress"; transferredBytes: number; totalBytes: number } | { type: "completed" } | { type: "failed"; errorCode: string };

export type TransferStateChanged = {
	transferIdentifier: string,
	state: TransferState,
};

export type TransferSummary = {
	transferIdentifier: string,
	itemCount: number,
	totalBytes: number,
};
