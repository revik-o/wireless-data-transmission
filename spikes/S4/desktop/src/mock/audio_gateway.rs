use zbus::interface;

pub(crate) struct MockAudioGateway {
    pub(crate) address: String,
}

#[interface(name = "org.pipewire.Telephony.AudioGateway1")]
impl MockAudioGateway {
    #[zbus(property)]
    fn address(&self) -> String {
        self.address.clone()
    }
}
