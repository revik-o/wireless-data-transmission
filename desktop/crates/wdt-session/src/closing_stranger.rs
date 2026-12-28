use std::future::Future;
use std::sync::{Arc, Mutex, PoisonError};

use tokio::sync::watch;

use crate::{ClosingPlace, ConnectionLimits};

#[derive(Clone, bon::Builder)]
pub(crate) struct ClosingStranger {
    limits: Arc<ConnectionLimits>,
    #[builder(skip)]
    place: Arc<Mutex<Option<ClosingPlace>>>,
    #[builder(skip)]
    eviction: watch::Sender<bool>,
}

impl ClosingStranger {
    pub(crate) fn begin(&self) {
        self.place
            .lock()
            .unwrap_or_else(PoisonError::into_inner)
            .get_or_insert_with(|| self.limits.take_closing_place(self.eviction.clone()));
    }

    pub(crate) fn end(&self) {
        self.place.lock().unwrap_or_else(PoisonError::into_inner).take();
    }

    pub(crate) fn has_begun(&self) -> bool {
        self.place.lock().unwrap_or_else(PoisonError::into_inner).is_some()
    }

    pub(crate) fn is_evicted(&self) -> bool {
        *self.eviction.borrow()
    }

    pub(crate) async fn evicted(&self) {
        let _ = self.eviction.subscribe().wait_for(|is_evicted| *is_evicted).await;
    }

    pub(crate) async fn unless_evicted<Work: Future>(stranger: Option<&Self>, work: Work) -> Option<Work::Output> {
        let evicted = async {
            match stranger {
                Some(stranger) => stranger.evicted().await,
                None => std::future::pending().await,
            }
        };
        tokio::select! {
            biased;
            () = evicted => None,
            output = work => Some(output),
        }
    }
}
