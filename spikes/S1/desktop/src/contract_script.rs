use std::io::{Read, Write};

use sha2::{Digest, Sha256};

use crate::contract::{
    BULK_MESSAGE_BYTES, BULK_MESSAGE_COUNT, DIGEST_BYTES, DONE_MESSAGE, PING_MESSAGE, PONG_MESSAGE,
};
use crate::error::SpikeError;
use crate::secure_channel::SecureChannel;

pub fn run_initiator_script<Stream: Read + Write>(
    channel: &mut SecureChannel<Stream>,
) -> Result<(), SpikeError> {
    channel.send(PING_MESSAGE)?;
    expect_message(channel.receive()?, PONG_MESSAGE, "pong")?;
    let mut digest = Sha256::new();
    let mut bulk_message = vec![0u8; BULK_MESSAGE_BYTES];
    for _ in 0..BULK_MESSAGE_COUNT {
        rand::fill(bulk_message.as_mut_slice());
        digest.update(&bulk_message);
        channel.send(&bulk_message)?;
    }
    channel.send(DONE_MESSAGE)?;
    let responder_digest = channel.receive()?;
    if responder_digest.len() != DIGEST_BYTES {
        return Err(SpikeError::UnexpectedDigestLength {
            received_length: responder_digest.len(),
        });
    }
    if responder_digest != digest.finalize().as_slice() {
        return Err(SpikeError::DigestMismatch);
    }
    Ok(())
}

pub fn run_responder_script<Stream: Read + Write>(
    channel: &mut SecureChannel<Stream>,
) -> Result<(), SpikeError> {
    expect_message(channel.receive()?, PING_MESSAGE, "ping")?;
    channel.send(PONG_MESSAGE)?;
    let mut digest = Sha256::new();
    let mut received_message_count = 0;
    loop {
        let message = channel.receive()?;
        if message == DONE_MESSAGE {
            break;
        }
        if message.len() != BULK_MESSAGE_BYTES {
            return Err(SpikeError::UnexpectedBulkMessageLength {
                message_index: received_message_count,
                received_length: message.len(),
                expected_length: BULK_MESSAGE_BYTES,
            });
        }
        digest.update(message);
        received_message_count += 1;
    }
    if received_message_count != BULK_MESSAGE_COUNT {
        return Err(SpikeError::UnexpectedBulkMessageCount {
            received_count: received_message_count,
            expected_count: BULK_MESSAGE_COUNT,
        });
    }
    channel.send(&digest.finalize())
}

fn expect_message(
    received: &[u8],
    expected: &[u8],
    expected_name: &'static str,
) -> Result<(), SpikeError> {
    if received == expected {
        Ok(())
    } else {
        Err(SpikeError::UnexpectedMessage {
            expected: expected_name,
            received_length: received.len(),
        })
    }
}
