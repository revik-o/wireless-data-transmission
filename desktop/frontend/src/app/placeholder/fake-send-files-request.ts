import { SendFilesRequest } from '../bridge/generated/ipc-contract';

export const fakeSendFilesRequest: SendFilesRequest = {
  peerFingerprint: 'fake-peer-fingerprint',
  filePaths: ['/fake/report.pdf', '/fake/photo.jpg', '/fake/notes.txt'],
};
