use snow::types::Random;

pub(crate) struct FixedRandom(pub(crate) [u8; 32]);

impl Random for FixedRandom {
    fn try_fill_bytes(&mut self, destination: &mut [u8]) -> Result<(), snow::Error> {
        for (target, byte) in destination.iter_mut().zip(self.0) {
            *target = byte;
        }
        Ok(())
    }
}
