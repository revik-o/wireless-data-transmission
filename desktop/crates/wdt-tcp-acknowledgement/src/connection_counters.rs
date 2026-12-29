use windows_sys::Win32::Networking::WinSock::TCPSTATE_CLOSE_WAIT;

#[derive(Clone, Copy, Debug, bon::Builder)]
pub struct ConnectionCounters {
    pub state: i32,
    pub bytes_in_flight: u32,
    pub bytes_out: u64,
    pub retransmitted_bytes: u32,
    pub received_bytes: u64,
}

impl ConnectionCounters {
    pub fn has_received_the_end(self) -> bool {
        self.state == TCPSTATE_CLOSE_WAIT
    }
}
