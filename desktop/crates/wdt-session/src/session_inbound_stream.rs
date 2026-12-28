use std::future::Future;
use std::pin::Pin;
use std::task::{Context, Poll, ready};

use tokio::sync::{mpsc, oneshot};
use tokio_stream::Stream;

use crate::{RecordWithdrawal, SessionEndReason, SessionInbound, TransportFailure};

#[derive(bon::Builder)]
#[builder(start_fn(vis = "pub(crate)"))]
pub struct SessionInboundStream {
    records: mpsc::Receiver<SessionInbound>,
    end: Option<oneshot::Receiver<SessionEndReason>>,
    withdrawal: RecordWithdrawal,
}

impl Stream for SessionInboundStream {
    type Item = SessionInbound;

    fn poll_next(mut self: Pin<&mut Self>, context: &mut Context<'_>) -> Poll<Option<SessionInbound>> {
        while let Some(record) = ready!(self.records.poll_recv(context)) {
            if self.withdrawal.reason().is_none() {
                return Poll::Ready(Some(record));
            }
        }
        let Some(end) = self.end.as_mut() else {
            return Poll::Ready(None);
        };
        let reason = ready!(Pin::new(end).poll(context));
        self.end = None;
        let reason = reason.unwrap_or(SessionEndReason::Failed(TransportFailure::Unexpected));
        Poll::Ready(Some(SessionInbound::Ended(reason)))
    }
}
