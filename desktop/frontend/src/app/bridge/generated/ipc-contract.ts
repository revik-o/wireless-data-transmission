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
