use std::io::{BufWriter, Read, Write};

use crate::contract::MAXIMUM_NOISE_MESSAGE_BYTES;
use crate::error::SpikeError;

const LENGTH_PREFIX_BYTES: usize = 2;

pub fn write_frame(writer: &mut impl Write, payload: &[u8]) -> Result<(), SpikeError> {
    if payload.len() > MAXIMUM_NOISE_MESSAGE_BYTES {
        return Err(SpikeError::FrameTooLarge {
            length: payload.len(),
            maximum: MAXIMUM_NOISE_MESSAGE_BYTES,
        });
    }
    let length = u16::try_from(payload.len()).map_err(|_| SpikeError::FrameTooLarge {
        length: payload.len(),
        maximum: MAXIMUM_NOISE_MESSAGE_BYTES,
    })?;
    writer.write_all(&length.to_be_bytes())?;
    writer.write_all(payload)?;
    writer.flush()?;
    Ok(())
}

pub fn frame_writer<Stream: Write>(stream: Stream) -> BufWriter<Stream> {
    BufWriter::with_capacity(LENGTH_PREFIX_BYTES + MAXIMUM_NOISE_MESSAGE_BYTES, stream)
}

pub fn read_frame(reader: &mut impl Read, destination: &mut Vec<u8>) -> Result<(), SpikeError> {
    let mut length_prefix = [0u8; LENGTH_PREFIX_BYTES];
    reader.read_exact(&mut length_prefix)?;
    let length = usize::from(u16::from_be_bytes(length_prefix));
    destination.clear();
    destination.resize(length, 0);
    reader.read_exact(destination)?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use std::io::Cursor;

    use super::*;

    #[test]
    fn writes_length_prefix_in_big_endian() {
        let mut written = Vec::new();

        write_frame(&mut written, &[7u8; 258]).unwrap();

        assert_eq!(&written[..2], &[0x01, 0x02]);
        assert_eq!(written.len(), 260);
    }

    #[test]
    fn round_trips_a_frame_of_maximum_size() {
        let payload = vec![9u8; MAXIMUM_NOISE_MESSAGE_BYTES];
        let mut written = Vec::new();
        write_frame(&mut written, &payload).unwrap();
        let mut destination = Vec::new();

        read_frame(&mut Cursor::new(written), &mut destination).unwrap();

        assert_eq!(destination, payload);
    }

    #[test]
    fn frame_writer_delivers_prefix_and_payload_in_one_write_call() {
        struct CountingWriter {
            write_call_count: usize,
        }
        impl Write for CountingWriter {
            fn write(&mut self, buffer: &[u8]) -> std::io::Result<usize> {
                self.write_call_count += 1;
                Ok(buffer.len())
            }
            fn flush(&mut self) -> std::io::Result<()> {
                Ok(())
            }
        }
        let mut writer = frame_writer(CountingWriter {
            write_call_count: 0,
        });

        write_frame(&mut writer, &[1u8; MAXIMUM_NOISE_MESSAGE_BYTES]).unwrap();

        assert_eq!(writer.get_ref().write_call_count, 1);
    }

    #[test]
    fn round_trips_an_empty_frame() {
        let mut written = Vec::new();
        write_frame(&mut written, &[]).unwrap();
        let mut destination = vec![1u8];

        read_frame(&mut Cursor::new(written), &mut destination).unwrap();

        assert!(destination.is_empty());
    }

    #[test]
    fn rejects_a_payload_above_the_maximum() {
        let mut written = Vec::new();

        let outcome = write_frame(&mut written, &vec![0u8; MAXIMUM_NOISE_MESSAGE_BYTES + 1]);

        assert!(matches!(outcome, Err(SpikeError::FrameTooLarge { .. })));
        assert!(written.is_empty());
    }

    #[test]
    fn fails_when_the_stream_ends_inside_a_frame() {
        let mut destination = Vec::new();

        let outcome = read_frame(&mut Cursor::new(vec![0x00, 0x05, 1, 2]), &mut destination);

        assert!(matches!(outcome, Err(SpikeError::InputOutput(_))));
    }
}
