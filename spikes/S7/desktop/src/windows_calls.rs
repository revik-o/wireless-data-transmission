use std::io;
use std::net::TcpStream;
use std::os::windows::io::AsRawSocket;
use std::ptr;

use windows_sys::Win32::Networking::WinSock::{SIO_TCP_INFO, SOCKET, TCP_INFO_v0, WSAGetLastError, WSAIoctl};
use windows_sys::Win32::System::ProcessStatus::{K32GetPerformanceInfo, PERFORMANCE_INFORMATION};

pub fn tcp_information(stream: &TcpStream) -> io::Result<TCP_INFO_v0> {
    let version = 0_u32;
    let mut information = TCP_INFO_v0::default();
    let mut returned = 0;
    let status = unsafe {
        WSAIoctl(
            stream.as_raw_socket() as SOCKET,
            SIO_TCP_INFO,
            ptr::from_ref(&version).cast(),
            size_of::<u32>() as u32,
            ptr::from_mut(&mut information).cast(),
            size_of::<TCP_INFO_v0>() as u32,
            &raw mut returned,
            ptr::null_mut(),
            None,
        )
    };
    if status != 0 {
        return Err(io::Error::from_raw_os_error(unsafe { WSAGetLastError() }));
    }
    if returned as usize != size_of::<TCP_INFO_v0>() {
        return Err(io::Error::other(format!("SIO_TCP_INFO returned {returned} bytes")));
    }
    Ok(information)
}

pub fn nonpaged_pool_bytes() -> io::Result<u64> {
    let mut information = PERFORMANCE_INFORMATION::default();
    let size = size_of::<PERFORMANCE_INFORMATION>() as u32;
    if unsafe { K32GetPerformanceInfo(&raw mut information, size) } == 0 {
        return Err(io::Error::last_os_error());
    }
    Ok(information.KernelNonpaged as u64 * information.PageSize as u64)
}
